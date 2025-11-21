"""
Embedding generation and management utilities.
"""

import os
import json
import time
import numpy as np
import openai
import pandas as pd
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from tqdm import tqdm
import warnings

logger = logging.getLogger(__name__)

# Backend data paths configuration
BACKEND_DATA_DIR = Path(__file__).parent.parent / "data" / "mentors"
MENTOR_EMBEDDINGS_PATH = BACKEND_DATA_DIR / "mentor_embeddings.json"
MENTOR_DATA_PATH = BACKEND_DATA_DIR / "mentors_for_matching.xlsx"

def validate_backend_mentor_data() -> Tuple[bool, List[str]]:
    errors = []
    if not BACKEND_DATA_DIR.exists():
        errors.append(f"Backend mentor data directory not found: {BACKEND_DATA_DIR}")
        return False, errors
    if not MENTOR_EMBEDDINGS_PATH.exists():
        errors.append(f"Mentor embeddings file not found: {MENTOR_EMBEDDINGS_PATH}")
    if not MENTOR_DATA_PATH.exists():
        errors.append(f"Mentor data file not found: {MENTOR_DATA_PATH}")
    if MENTOR_EMBEDDINGS_PATH.exists():
        try:
            with open(MENTOR_EMBEDDINGS_PATH, 'r') as f:
                embeddings_data = json.load(f)
            if not isinstance(embeddings_data, dict):
                errors.append("Mentor embeddings file is not a valid dictionary structure")
            elif len(embeddings_data) == 0:
                errors.append("Mentor embeddings file is empty")
            else:
                sample_key = next(iter(embeddings_data.keys()))
                sample_embedding = embeddings_data[sample_key]
                if not isinstance(sample_embedding, list) or len(sample_embedding) == 0:
                    errors.append("Invalid embedding format in mentor embeddings file")
        except Exception as e:
            errors.append(f"Error validating mentor embeddings file: {e}")
    if MENTOR_DATA_PATH.exists():
        try:
            df = pd.read_excel(MENTOR_DATA_PATH)
            required_columns = ['mentor_id', 'Lead Full Name', 'Lead Job Title', 'Company Name']
            missing_columns = [col for col in required_columns if col not in df.columns]
            if missing_columns:
                errors.append(f"Missing required columns in mentor data: {missing_columns}")
            if len(df) == 0:
                errors.append("Mentor data file is empty")
        except Exception as e:
            errors.append(f"Error validating mentor data file: {e}")
    return len(errors) == 0, errors

def load_backend_mentor_data() -> pd.DataFrame:
    if not MENTOR_DATA_PATH.exists():
        raise FileNotFoundError(f"Backend mentor data not found: {MENTOR_DATA_PATH}")
    try:
        mentors_df = pd.read_excel(MENTOR_DATA_PATH)
        required_columns = [
            'mentor_id', 'Lead Full Name', 'Lead First Name', 'Lead Last Name',
            'Lead Job Title', 'Company Name'
        ]
        missing_columns = [col for col in required_columns if col not in mentors_df.columns]
        if missing_columns:
            raise ValueError(f"Missing required columns in mentor data: {missing_columns}")
        mentors_df['mentor_id'] = mentors_df['mentor_id'].astype(str)
        optional_fields = {
            'Company Industry': 'Unknown',
            'Lead Summary': '',
            'Lead Location Country Name': 'Unknown',
            'Lead Years In Position': 0,
            'Lead Years In Company': 0,
            'Email': 'unknown@example.com'
        }
        for field, default_value in optional_fields.items():
            if field in mentors_df.columns:
                mentors_df[field] = mentors_df[field].fillna(default_value)
        logger.info(f"Loaded {len(mentors_df)} mentors from backend data")
        return mentors_df
    except Exception as e:
        logger.error(f"Error loading backend mentor data: {e}")
        raise

def get_embedding_with_retry(
    api_client: openai.OpenAI,
    text_batch: List[str],
    model: str,
    max_retries: int = 5,
    initial_delay: float = 1.0
) -> List[Optional[List[float]]]:
    """
    Get embeddings for a batch of texts with retry logic.
    
    Args:
        api_client: OpenAI client instance
        text_batch: List of texts to embed
        model: Embedding model name
        max_retries: Maximum number of retry attempts
        initial_delay: Initial delay between retries (exponential backoff)
        
    Returns:
        List of embeddings (None for failed texts)
    """
    for attempt in range(max_retries):
        try:
            response = api_client.embeddings.create(
                input=text_batch,
                model=model
            )
            
            # Extract embeddings from response
            embeddings = []
            for item in response.data:
                embeddings.append(item.embedding)
            
            return embeddings
            
        except openai.RateLimitError as e:
            delay = initial_delay * (2 ** attempt)
            logger.warning(f"Rate limit hit, retrying in {delay:.1f}s (attempt {attempt + 1}/{max_retries})")
            time.sleep(delay)
            
        except openai.APIError as e:
            delay = initial_delay * (2 ** attempt)
            logger.warning(f"API error: {e}, retrying in {delay:.1f}s (attempt {attempt + 1}/{max_retries})")
            time.sleep(delay)
            
        except Exception as e:
            logger.error(f"Unexpected error in embedding generation: {e}")
            break
    
    logger.error(f"Failed to get embeddings after {max_retries} attempts")
    return [None] * len(text_batch)

def generate_embeddings_batch(
    texts: List[str],
    batch_size: int,
    model: str,
    api_client: openai.OpenAI
) -> List[Optional[List[float]]]:
    """
    Generate embeddings for a list of texts in batches.
    
    Args:
        texts: List of texts to embed
        batch_size: Number of texts to process in each batch
        model: Embedding model name
        api_client: OpenAI client instance
        
    Returns:
        List of embeddings (None for failed texts)
    """
    all_embeddings = []
    
    # Process in batches
    for i in tqdm(range(0, len(texts), batch_size), desc="Generating embeddings"):
        batch = texts[i:i + batch_size]
        batch_embeddings = get_embedding_with_retry(api_client, batch, model)
        all_embeddings.extend(batch_embeddings)
        
        # Small delay between batches to be respectful to the API
        time.sleep(0.1)
    
    return all_embeddings

def save_embeddings(embeddings_dict: Dict[str, np.ndarray], filepath: str) -> None:
    """
    Save embeddings dictionary to JSON file.
    
    Args:
        embeddings_dict: Dictionary mapping IDs to embedding arrays
        filepath: Path to save the embeddings file
    """
    # Convert numpy arrays to lists for JSON serialization
    serializable_dict = {}
    for key, embedding in embeddings_dict.items():
        if isinstance(embedding, np.ndarray):
            serializable_dict[key] = embedding.tolist()
        else:
            serializable_dict[key] = embedding
    
    try:
        with open(filepath, 'w') as f:
            json.dump(serializable_dict, f, indent=2)
        logger.info(f"Saved {len(embeddings_dict)} embeddings to {filepath}")
    except Exception as e:
        logger.error(f"Error saving embeddings to {filepath}: {e}")

def load_embeddings(filepath: Optional[str] = None) -> Dict[str, np.ndarray]:
    if filepath is None:
        filepath = str(MENTOR_EMBEDDINGS_PATH)
        logger.info(f"Loading mentor embeddings from backend: {filepath}")
    if not os.path.exists(filepath):
        logger.info(f"Embeddings file not found: {filepath}. Starting with empty embeddings.")
        return {}
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        embeddings_dict = {}
        for key, embedding in data.items():
            if isinstance(embedding, list) and len(embedding) > 0:
                embeddings_dict[key] = np.array(embedding)
            else:
                logger.warning(f"Invalid embedding for key {key}, skipping")
        logger.info(f"Loaded {len(embeddings_dict)} embeddings from {filepath}")
        return embeddings_dict
    except Exception as e:
        logger.error(f"Error loading embeddings from {filepath}: {e}")
        return {}

def compute_all_similarities(
    venture_embeddings: Dict[str, np.ndarray],
    mentor_embeddings: Dict[str, np.ndarray]
) -> Dict[str, Dict[str, float]]:
    """
    Compute cosine similarities between all venture-mentor pairs.
    
    Args:
        venture_embeddings: Dictionary of venture embeddings
        mentor_embeddings: Dictionary of mentor embeddings
        
    Returns:
        Nested dictionary: {venture_id: {mentor_id: similarity_score}}
    """
    from sklearn.metrics.pairwise import cosine_similarity
    
    similarities = {}
    
    logger.info(f"Computing similarities for {len(venture_embeddings)} ventures and {len(mentor_embeddings)} mentors")
    
    for venture_id, venture_emb in tqdm(venture_embeddings.items(), desc="Computing similarities"):
        similarities[venture_id] = {}
        
        # Reshape venture embedding for sklearn
        venture_emb_reshaped = venture_emb.reshape(1, -1)
        
        for mentor_id, mentor_emb in mentor_embeddings.items():
            # Reshape mentor embedding for sklearn
            mentor_emb_reshaped = mentor_emb.reshape(1, -1)
            
            # Compute cosine similarity
            similarity = cosine_similarity(venture_emb_reshaped, mentor_emb_reshaped)[0][0]
            similarities[venture_id][mentor_id] = float(similarity)
    
    logger.info("Similarity computation completed")
    return similarities

def generate_and_save_missing_mentor_embeddings(mentors_df, loaded_mentor_embs, config, client):
    """
    Generate embeddings for mentors missing from the loaded embeddings, save updated embeddings.
    """
    import numpy as np
    from .data_loader import prepare_mentor_text
    unique_mentor_ids = mentors_df['mentor_id'].unique()
    mentors_to_embed = [mid for mid in unique_mentor_ids 
                       if mid not in loaded_mentor_embs or 
                       not isinstance(loaded_mentor_embs.get(mid), np.ndarray) or 
                       loaded_mentor_embs.get(mid).size == 0]
    if mentors_to_embed:
        logger.info(f"Generating embeddings for {len(mentors_to_embed)} mentors.")
        mentor_texts = [prepare_mentor_text(mentors_df[mentors_df['mentor_id'] == mid].iloc[0]) 
                      for mid in mentors_to_embed]
        new_m_embs = generate_embeddings_batch(
            mentor_texts, config.batch_size, config.embedding_model, client
        )
        for mid, emb in zip(mentors_to_embed, new_m_embs):
            if emb:
                loaded_mentor_embs[mid] = np.array(emb)
        # Save updated embeddings
        from pathlib import Path
        emb_path = getattr(config, 'mentor_embeddings_path', None)
        if not emb_path:
            emb_path = str(Path(config.data_dir) / 'mentors' / 'mentor_embeddings.json')
        save_embeddings(loaded_mentor_embs, emb_path)
        logger.info(f"Saved updated mentor embeddings to {emb_path}")
    return loaded_mentor_embs

