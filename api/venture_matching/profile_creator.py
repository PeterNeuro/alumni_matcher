"""
Profile creator module for processing raw venture documents into structured JSON profiles.
"""

import os
import json
import logging
import tempfile
from typing import Dict, Any, List, Optional
from datetime import datetime
import openai
from docx import Document
import PyPDF2
import pandas as pd
from .schemas import VENTURE_SCHEMA, create_venture_id, validate_venture_profile

logger = logging.getLogger(__name__)

class VentureProfileCreator:
    """Creates structured venture profiles from raw documents."""
    
    def __init__(self, openai_client):
        self.client = openai_client
        self.profile_schema = VENTURE_SCHEMA  # Use the actual schema
    
    def extract_text_from_pdf(self, file_path: str) -> str:
        """Extract text from PDF file."""
        try:
            text = ""
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                for page in pdf_reader.pages:
                    text += page.extract_text() + "\n"
            return text.strip()
        except Exception as e:
            logger.error(f"Error extracting text from PDF {file_path}: {str(e)}")
            return ""
    
    def extract_text_from_docx(self, file_path: str) -> str:
        """Extract text from Word document."""
        try:
            doc = Document(file_path)
            text = ""
            for paragraph in doc.paragraphs:
                text += paragraph.text + "\n"
            return text.strip()
        except Exception as e:
            logger.error(f"Error extracting text from DOCX {file_path}: {str(e)}")
            return ""
    
    def extract_text_from_txt(self, file_path: str) -> str:
        """Extract text from plain text file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                return file.read().strip()
        except Exception as e:
            logger.error(f"Error extracting text from TXT {file_path}: {str(e)}")
            return ""
    
    def extract_text_from_file(self, file_path: str) -> str:
        """Extract text from various file formats."""
        file_extension = os.path.splitext(file_path)[1].lower()
        
        if file_extension == '.pdf':
            return self.extract_text_from_pdf(file_path)
        elif file_extension in ['.docx', '.doc']:
            return self.extract_text_from_docx(file_path)
        elif file_extension == '.txt':
            return self.extract_text_from_txt(file_path)
        else:
            logger.warning(f"Unsupported file format: {file_extension}")
            return ""
    
    def create_profile_from_documents(self, documents: List[Dict], venture_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Create a single venture profile from multiple documents by merging their content.
        
        Args:
            documents: List of document dictionaries with 'filename' and 'content' keys
            venture_name: Optional venture name to use in the profile
            
        Returns:
            Single merged profile dictionary
        """
        if not documents:
            raise ValueError("No documents provided")
        
        try:
            # Merge all document content
            merged_content = ""
            document_sources = []
            
            for doc in documents:
                filename = doc.get('filename', 'unknown')
                content = doc.get('content', '')
                
                if content.strip():
                    merged_content += f"\n\n=== Content from {filename} ===\n\n"
                    merged_content += content
                    document_sources.append(filename)
            
            if not merged_content.strip():
                raise ValueError("No valid content found in any document")
            
            logger.info(f"Merged content from {len(document_sources)} documents: {', '.join(document_sources)}")
            
            # Create a single profile from the merged content
            profile = self.create_profile_from_text(merged_content, venture_name)
            
            # Add metadata about source documents
            if profile:
                profile['metadata']['source_documents'] = document_sources
                profile['metadata']['document_count'] = len(document_sources)
                
            return profile
            
        except Exception as e:
            logger.error(f"Error creating profile from documents: {str(e)}")
            raise

    def create_profile_from_text(self, text: str, venture_name: str = None) -> Dict[str, Any]:
        """Create a structured venture profile from extracted text using AI."""
        # Use the actual schema for the prompt
        system_prompt = f"""
        You are an expert venture analyst. Your task is to analyze raw text from venture documents 
        (pitch decks, business plans, etc.) and extract structured information to create a comprehensive 
        venture profile.
        
        You must return a valid JSON object that follows this exact schema (all required fields must be present and non-empty, use 'Not specified' if unknown):
        {json.dumps(self.profile_schema['properties'], indent=2).replace('{', '{{').replace('}', '}}')}
        
        Guidelines for extraction:
        - All required fields must be present and non-empty. If information is missing, use 'Not specified' for strings, [] for arrays, and {{}} for objects.
        - 'metadata.venture_name' is required. Extract the company/venture name if possible.
        - 'one_line_pitch', 'problem_statement', 'solution_overview' must be concise and non-empty.
        - For nested objects, fill as much as possible from the text.
        - Do not include any fields not in the schema.
        
        IMPORTANT: Return ONLY the JSON object, no other text.
        """
        user_prompt = f"""
        Venture Name (if known): {venture_name or 'Not specified'}
        
        Document Text:
        {text[:8000]}
        
        Please analyze this text and create a structured venture profile following the schema provided.
        """
        try:
            response = self.client.chat.completions.create(
                model="gpt-4.1-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.3,
                max_tokens=2000
            )
            profile_text = response.choices[0].message.content.strip()
            try:
                profile = json.loads(profile_text)
                # Ensure all required fields are present and non-empty
                profile = self._ensure_schema_compliance(profile, venture_name)
                # Add metadata fields if missing
                if 'metadata' not in profile:
                    profile['metadata'] = {}
                if 'venture_name' not in profile['metadata'] or not profile['metadata']['venture_name']:
                    profile['metadata']['venture_name'] = venture_name or 'Not specified'
                # Set document_type and date_prepared if missing
                profile['metadata'].setdefault('document_type', 'venture_profile')
                profile['metadata'].setdefault('date_prepared', datetime.now().strftime('%Y-%m-%d'))
                profile['metadata'].setdefault('prepared_by', 'AI Profile Creator')
                # Generate venture_id
                profile['id'] = create_venture_id(profile)
                return profile
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse AI response as JSON: {str(e)}")
                logger.error(f"AI Response: {profile_text}")
                return self._create_fallback_profile(venture_name, text)
        except Exception as e:
            logger.error(f"Error creating profile from text: {str(e)}")
            return self._create_fallback_profile(venture_name, text)

    def _ensure_schema_compliance(self, profile: Dict[str, Any], venture_name: str = None) -> Dict[str, Any]:
        # Ensure all required fields are present and non-empty, fill with 'Not specified' if missing
        required_fields = ['metadata', 'one_line_pitch', 'problem_statement', 'solution_overview']
        for field in required_fields:
            if field not in profile or not profile[field]:
                if field == 'metadata':
                    profile['metadata'] = {'venture_name': venture_name or 'Not specified'}
                else:
                    profile[field] = 'Not specified'
        # Ensure metadata.venture_name
        if 'venture_name' not in profile['metadata'] or not profile['metadata']['venture_name']:
            profile['metadata']['venture_name'] = venture_name or 'Not specified'
        # Fill optional objects if missing
        for obj_field in ['technology_summary', 'market_opportunity', 'team_composition']:
            if obj_field not in profile:
                profile[obj_field] = {}
        # Ensure team_composition.founders is a list
        if 'team_composition' in profile and 'founders' not in profile['team_composition']:
            profile['team_composition']['founders'] = []
        return profile

    def _create_fallback_profile(self, venture_name: str, text: str) -> Dict[str, Any]:
        # Fallback: create a minimally valid profile
        profile = {
            'metadata': {
                'venture_name': venture_name or 'Not specified',
                'document_type': 'venture_profile',
                'date_prepared': datetime.now().strftime('%Y-%m-%d'),
                'prepared_by': 'AI Profile Creator'
            },
            'one_line_pitch': 'Not specified',
            'problem_statement': 'Not specified',
            'solution_overview': 'Not specified',
            'technology_summary': {},
            'market_opportunity': {},
            'team_composition': {'founders': []}
        }
        profile['id'] = create_venture_id(profile)
        return profile
    
    def process_documents(self, file_paths: List[str], venture_name: str = None) -> List[Dict[str, Any]]:
        """Process multiple documents and create venture profiles."""
        profiles = []
        
        for file_path in file_paths:
            logger.info(f"Processing document: {os.path.basename(file_path)}")
            
            # Extract text from document
            text = self.extract_text_from_file(file_path)
            
            if not text:
                logger.warning(f"No text extracted from {file_path}")
                continue
            
            # Create profile from text
            profile = self.create_profile_from_text(text, venture_name)
            
            # Ensure data_sources exists
            if 'metadata' not in profile:
                profile['metadata'] = {}
            if 'data_sources' not in profile['metadata'] or not isinstance(profile['metadata']['data_sources'], list):
                profile['metadata']['data_sources'] = []
            profile['metadata']['data_sources'].append(os.path.basename(file_path))
            
            profiles.append(profile)
            logger.info(f"Created profile for: {profile['metadata'].get('venture_name', 'Unknown')}")
        
        return profiles
    
    def save_profiles(self, profiles: List[Dict[str, Any]], output_dir: str) -> List[str]:
        os.makedirs(output_dir, exist_ok=True)
        saved_files = []
        for profile in profiles:
            venture_id = profile.get('id', create_venture_id(profile))
            filename = f"{venture_id}_profile.json"
            file_path = os.path.join(output_dir, filename)
            # Validate before saving
            errors = validate_venture_profile(profile, filename)
            if errors:
                logger.error(f"Validation errors in generated profile: {errors}")
                continue
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(profile, f, indent=2, ensure_ascii=False)
                saved_files.append(file_path)
                logger.info(f"Saved profile to: {file_path}")
            except Exception as e:
                logger.error(f"Error saving profile to {file_path}: {str(e)}")
        return saved_files

