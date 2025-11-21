"""
Matching utilities for generating match reports and AI alignment scoring.
"""

import os
import json
import time
import pandas as pd
import openai
import logging
from typing import Dict, Any, List, Tuple, Optional
from tqdm import tqdm
from .embeddings import (
    MENTOR_EMBEDDINGS_PATH,
    MENTOR_DATA_PATH,
    validate_backend_mentor_data,
    load_backend_mentor_data,
    load_embeddings
)
# Import job_progress for UI updates
try:
    from app import job_progress, WORKFLOW_STEPS
except ImportError:
    job_progress = None
    WORKFLOW_STEPS = None

logger = logging.getLogger(__name__)

def generate_match_report(
    similarities: Dict[str, Dict[str, float]],
    ventures_map: Dict[str, Dict[str, Any]],
    output_prefix: str,
    mentors_df: Optional[pd.DataFrame] = None
) -> pd.DataFrame:
    """
    Generate match report using backend mentor data by default.
    Args:
        similarities: Venture-mentor similarity scores
        ventures_map: Venture profile data
        output_prefix: Output file prefix
        mentors_df: Optional mentor DataFrame (loads from backend if None)
    Returns:
        Match report DataFrame
    """
    logger.info("Generating semantic match report with backend mentor data...")
    # Log the columns of mentors_df
    if mentors_df is not None:
        pass  # No debug log
    # Load mentor data from backend if not provided
    if mentors_df is None:
        try:
            mentors_df = load_backend_mentor_data()
        except Exception as e:
            logger.error(f"Failed to load backend mentor data: {e}")
            return pd.DataFrame()
    match_records = []
    for venture_id, mentor_similarities in similarities.items():
        if venture_id not in ventures_map:
            logger.warning(f"Venture {venture_id} not found in ventures map")
            continue
        venture_profile = ventures_map[venture_id]
        venture_name = venture_profile.get('metadata', {}).get('venture_name', venture_id)
        # Sort mentors by similarity score (descending)
        sorted_mentors = sorted(mentor_similarities.items(), key=lambda x: x[1], reverse=True)
        for rank, (mentor_id, similarity_score) in enumerate(sorted_mentors, 1):
            mentor_row = mentors_df[mentors_df['mentor_id'] == str(mentor_id)]
            if mentor_row.empty:
                logger.warning(f"Mentor {mentor_id} not found in mentors DataFrame")
                continue
            mentor_data = mentor_row.iloc[0]
            match_record = {
                'venture_id': venture_id,
                'venture_name': venture_name,
                'mentor_id': str(mentor_id),
                'mentor_name': mentor_data.get('mentor_name', mentor_data.get('Lead Full Name', 'Unknown')),
                'mentor_company': mentor_data.get('mentor_company', mentor_data.get('Company Name', 'Unknown')),
                'mentor_position': mentor_data.get('mentor_position', mentor_data.get('Lead Job Title', 'Unknown')),
                'mentor_industry': mentor_data.get('mentor_industry', mentor_data.get('Company Industry', 'Unknown')),
                'similarity_score': float(similarity_score),
                'normalized_score': int(float(similarity_score) * 100),
                'similarity_rank': rank
            }
            match_records.append(match_record)
    match_df = pd.DataFrame(match_records)
    if not match_df.empty:
        csv_path = f"{output_prefix}.csv"
        match_df.to_csv(csv_path, index=False, encoding='utf-8')
        logger.info(f"Match report saved to {csv_path}")
        try:
            with pd.ExcelWriter(f"{output_prefix}.xlsx", engine='openpyxl') as writer:
                match_df.to_excel(writer, sheet_name='Semantic Matches', index=False)
                venture_summaries = []
                for v_id, v_profile in ventures_map.items():
                    venture_summaries.append({
                        'venture_id': v_id,
                        'venture_name': v_profile.get('metadata', {}).get('venture_name', 'Unknown'),
                        'one_line_pitch': v_profile.get('one_line_pitch', 'N/A')
                    })
                pd.DataFrame(venture_summaries).to_excel(writer, sheet_name='Ventures', index=False)
                mentor_summary_cols = ['mentor_id', 'mentor_name', 'mentor_position', 'mentor_company', 'mentor_industry']
                available_cols = [col for col in mentor_summary_cols if col in mentors_df.columns]
                mentors_df[available_cols].drop_duplicates(subset=['mentor_id']).to_excel(
                    writer, sheet_name='Mentors', index=False
                )
            logger.info(f"Excel report saved to {output_prefix}.xlsx")
        except Exception as e:
            logger.error(f"Error saving Excel report: {e}")
        summary_stats = {
            'total_matches': len(match_df),
            'unique_ventures': match_df['venture_id'].nunique(),
            'unique_mentors': match_df['mentor_id'].nunique(),
            'avg_similarity': match_df['similarity_score'].mean(),
            'max_similarity': match_df['similarity_score'].max(),
            'min_similarity': match_df['similarity_score'].min()
        }
        summary_path = f"{output_prefix}_summary.json"
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary_stats, f, indent=2)
        logger.info(f"Generated {len(match_df)} matches for {match_df['venture_id'].nunique()} ventures")
    return match_df

def get_alignment_score_with_retry(
    api_client: openai.OpenAI,
    prompt_messages: List[Dict[str, str]],
    model: str,
    max_retries: int = 3,
    initial_delay: float = 5.0
) -> Optional[Dict[str, Any]]:
    """
    Get AI alignment score with retry logic.
    
    Args:
        api_client: OpenAI client instance
        prompt_messages: List of message dictionaries for the prompt
        model: Model name to use
        max_retries: Maximum number of retry attempts
        initial_delay: Initial delay between retries
        
    Returns:
        Parsed alignment score response or None if failed
    """
    for attempt in range(max_retries):
        try:
            response = api_client.chat.completions.create(
                model=model,
                messages=prompt_messages,
                temperature=0.3,
                max_tokens=1000
            )
            
            content = response.choices[0].message.content
            
            # Try to parse JSON response
            try:
                parsed_response = json.loads(content)
                return parsed_response
            except json.JSONDecodeError:
                logger.warning(f"Failed to parse JSON response: {content}")
                return None
                
        except openai.RateLimitError as e:
            delay = initial_delay * (2 ** attempt)
            logger.warning(f"Rate limit hit, retrying in {delay:.1f}s (attempt {attempt + 1}/{max_retries})")
            time.sleep(delay)
            
        except openai.APIError as e:
            delay = initial_delay * (2 ** attempt)
            logger.warning(f"API error: {e}, retrying in {delay:.1f}s (attempt {attempt + 1}/{max_retries})")
            time.sleep(delay)
            
        except Exception as e:
            logger.error(f"Unexpected error in alignment scoring: {e}")
            break
    
    logger.error(f"Failed to get alignment score after {max_retries} attempts")
    return None

def generate_alignment_score_for_pair(
    venture_profile: Dict[str, Any],
    mentor_series: pd.Series,
    model_name: str,
    api_client: openai.OpenAI
) -> Optional[Dict[str, Any]]:
    """
    Generate detailed alignment score for a venture-mentor pair.
    
    Args:
        venture_profile: Venture profile dictionary
        mentor_series: Pandas Series containing mentor data
        model_name: AI model name to use
        api_client: OpenAI client instance
        
    Returns:
        Alignment score dictionary or None if failed
    """
    # Prepare venture information
    venture_name = venture_profile.get('metadata', {}).get('venture_name', 'Unknown')
    venture_pitch = venture_profile.get('one_line_pitch', '')
    venture_problem = venture_profile.get('problem_statement', '')
    venture_solution = venture_profile.get('solution_overview', '')
    
    # Prepare mentor information
    mentor_name = f"{mentor_series.get('First Name', '')} {mentor_series.get('Last Name', '')}"
    mentor_position = mentor_series.get('Current Position', '')
    mentor_company = mentor_series.get('Current Company', '')
    mentor_industry = mentor_series.get('Industry', '')
    mentor_expertise = mentor_series.get('Expertise Areas', '')
    mentor_experience = mentor_series.get('Years of Experience', '')
    
    # Create alignment scoring prompt
    system_prompt = """You are an expert in venture-mentor matching. Your task is to evaluate the alignment between a startup venture and a potential mentor across multiple dimensions.

Please provide scores (1-10) for each dimension and an overall assessment. Respond in JSON format with the following structure:

{
    "industry_alignment": {
        "score": <1-10>,
        "rationale": "<explanation>"
    },
    "expertise_match": {
        "score": <1-10>,
        "rationale": "<explanation>"
    },
    "network_value": {
        "score": <1-10>,
        "rationale": "<explanation>"
    },
    "stage_appropriateness": {
        "score": <1-10>,
        "rationale": "<explanation>"
    },
    "overall_fit": {
        "score": <1-10>,
        "rationale": "<explanation>"
    },
    "key_benefits": ["<benefit1>", "<benefit2>", "<benefit3>"],
    "potential_concerns": ["<concern1>", "<concern2>"],
    "recommendation": "<Strong Match|Good Match|Moderate Match|Weak Match>",
    "vim_status": <true|false>
}

VIM (Very Important Match) should be true only for exceptional alignments with scores consistently above 8."""
    
    user_prompt = f"""Venture: {venture_name}
Pitch: {venture_pitch}
Problem: {venture_problem}
Solution: {venture_solution}

Mentor: {mentor_name}
Position: {mentor_position} at {mentor_company}
Industry: {mentor_industry}
Expertise: {mentor_expertise}
Experience: {mentor_experience} years

Please evaluate this venture-mentor pairing across all dimensions."""
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]
    
    return get_alignment_score_with_retry(api_client, messages, model_name)

def process_top_matches_for_alignment(
    match_report_df: pd.DataFrame,
    ventures_map: Dict[str, Dict[str, Any]],
    mentors_df: pd.DataFrame,
    results_output_dir: str,
    md_output_dir: str,
    top_n_filter: int,
    model_name: str,
    api_client: openai.OpenAI,
    job_id: Optional[str] = None
) -> pd.DataFrame:
    """
    Process top matches for detailed AI alignment scoring.
    
    Args:
        match_report_df: DataFrame containing semantic matches
        ventures_map: Dictionary mapping venture IDs to profile data
        mentors_df: DataFrame containing mentor data
        results_output_dir: Directory for CSV/Excel results
        md_output_dir: Directory for Markdown reports
        top_n_filter: Number of top matches per venture to process
        model_name: AI model name to use
        api_client: OpenAI client instance
        
    Returns:
        DataFrame containing alignment results
    """
    logger.info(f"Processing top {top_n_filter} matches per venture for AI alignment scoring...")
    
    # Filter to top N matches per venture
    top_matches = match_report_df.groupby('venture_id').head(top_n_filter)
    
    alignment_results = []
    
    # Process each match
    total = len(top_matches)
    for idx, (_, match_row) in enumerate(tqdm(top_matches.iterrows(), total=total, desc="AI alignment scoring")):
        venture_id = match_row['venture_id']
        mentor_id = match_row['mentor_id']
        
        # Get venture profile
        if venture_id not in ventures_map:
            logger.warning(f"Venture {venture_id} not found in ventures map")
            continue
        
        venture_profile = ventures_map[venture_id]
        
        # Get mentor data
        mentor_row = mentors_df[mentors_df['mentor_id'] == mentor_id]
        if mentor_row.empty:
            logger.warning(f"Mentor {mentor_id} not found in mentors DataFrame")
            continue
        
        mentor_series = mentor_row.iloc[0]
        
        # Generate alignment score
        alignment_result = generate_alignment_score_for_pair(
            venture_profile, mentor_series, model_name, api_client
        )
        
        if alignment_result:
            # Add match metadata
            result_record = {
                'venture_id': venture_id,
                'venture_name': match_row['venture_name'],
                'mentor_id': mentor_id,
                'mentor_name': match_row['mentor_name'],
                'mentor_company': match_row['mentor_company'],
                'similarity_score': match_row['similarity_score'],
                'similarity_rank': match_row['similarity_rank'],
                **alignment_result
            }
            
            alignment_results.append(result_record)
        
        # Small delay between API calls
        time.sleep(0.5)
        # Update progress for every call (1% increments from 76% to 90%)
        if job_id and job_progress is not None and WORKFLOW_STEPS is not None:
            # Map idx (0 to total-1) to percent (76 to 90)
            if total > 1:
                mapped_percent = 76 + int((idx / (total - 1)) * (90 - 76))
            else:
                mapped_percent = 90
            if mapped_percent > 90:
                mapped_percent = 90
            job_progress[job_id] = {
                "step": WORKFLOW_STEPS[8],
                "percent": mapped_percent,
                "message": f"AI-driven alignment scoring: {idx+1}/{total} complete"
            }
    
    # Create DataFrame
    alignment_df = pd.DataFrame(alignment_results)
    
    if not alignment_df.empty:
        # Save results
        csv_path = os.path.join(results_output_dir, 'alignment_results.csv')
        alignment_df.to_csv(csv_path, index=False)
        
        excel_path = os.path.join(results_output_dir, 'alignment_results.xlsx')
        alignment_df.to_excel(excel_path, index=False)
        
        logger.info(f"Alignment results saved to {csv_path} and {excel_path}")
        
        # Generate individual Markdown reports
        generate_individual_reports(alignment_df, ventures_map, mentors_df, md_output_dir)
    
    return alignment_df

def generate_individual_reports(
    alignment_df: pd.DataFrame,
    ventures_map: Dict[str, Dict[str, Any]],
    mentors_df: pd.DataFrame,
    md_output_dir: str
) -> None:
    """
    Generate individual Markdown reports for each venture.
    
    Args:
        alignment_df: DataFrame containing alignment results
        ventures_map: Dictionary mapping venture IDs to profile data
        mentors_df: DataFrame containing mentor data
        md_output_dir: Directory for Markdown reports
    """
    logger.info("Generating individual Markdown reports...")
    
    for venture_id in alignment_df['venture_id'].unique():
        venture_matches = alignment_df[alignment_df['venture_id'] == venture_id]
        venture_profile = ventures_map.get(venture_id, {})
        venture_name = venture_profile.get('metadata', {}).get('venture_name', venture_id)
        
        # Create Markdown content
        md_content = f"# {venture_name} - Mentor Matching Report\n\n"
        md_content += f"## Venture Overview\n"
        md_content += f"**Pitch:** {venture_profile.get('one_line_pitch', 'N/A')}\n\n"
        md_content += f"**Problem:** {venture_profile.get('problem_statement', 'N/A')}\n\n"
        md_content += f"**Solution:** {venture_profile.get('solution_overview', 'N/A')}\n\n"
        
        md_content += f"## Top Mentor Matches\n\n"
        
        for _, match in venture_matches.iterrows():
            md_content += f"### {match['mentor_name']} ({match['mentor_company']})\n\n"
            md_content += f"**Overall Fit:** {match.get('overall_fit', {}).get('score', 'N/A')}/10\n\n"
            md_content += f"**Recommendation:** {match.get('recommendation', 'N/A')}\n\n"
            
            if match.get('vim_status'):
                md_content += f"**🌟 VIM (Very Important Match)**\n\n"
            
            md_content += f"**Key Benefits:**\n"
            benefits = match.get('key_benefits', [])
            for benefit in benefits:
                md_content += f"- {benefit}\n"
            md_content += "\n"
            
            md_content += f"**Potential Concerns:**\n"
            concerns = match.get('potential_concerns', [])
            for concern in concerns:
                md_content += f"- {concern}\n"
            md_content += "\n"
        
        # Save Markdown file
        safe_filename = venture_name.replace(' ', '_').replace('/', '_').replace('\\\\', '_')
        md_path = os.path.join(md_output_dir, f"{safe_filename}_matches.md")
        
        with open(md_path, 'w', encoding='utf-8') as f:
            f.write(md_content)
    
    logger.info(f"Generated individual reports in {md_output_dir}")

