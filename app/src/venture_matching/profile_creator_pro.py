"""
Enhanced Profile creator module for processing raw venture documents into structured JSON profiles.
Incorporates o3 reasoning model with structured schema approach for superior performance.
"""

__all__ = ["EnhancedVentureProfileCreator"]

import os
import json
import logging
import tempfile
import time
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
import openai
from docx import Document
import PyPDF2
import pandas as pd
import re
from .schemas import VENTURE_SCHEMA, create_venture_id, validate_venture_profile

logger = logging.getLogger(__name__)

class EnhancedVentureProfileCreator:
    """Creates structured venture profiles using o3 reasoning model with schema-based function calling."""
    
    def __init__(self, openai_client):
        self.client = openai_client
        self.profile_schema = VENTURE_SCHEMA  # Use the actual schema
        # Enhanced context window size
        self.max_context_size = 150000
        
        # Model configuration for o3 reasoning
        self.primary_model = "o3"
        self.fallback_model = "gpt-4o"
        self.max_retries = 2
        self.retry_delay = 5
        self.max_completion_tokens = 100000
        self.request_timeout = 600
        
        # Alumni matching schema for structured output
        self.alumni_matching_schema = {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "title": "Venture Profile for Alumni Matching",
            "type": "object",
            "properties": {
                "metadata": {
                    "type": "object",
                    "properties": {
                        "venture_name": {"type": "string"},
                        "document_type": {"type": "string", "default": "alumni_matching_profile"},
                        "date_prepared": {"type": "string", "format": "date", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
                        "prepared_by": {"type": "string"},
                        "analysis_version": {"type": "string"}
                    },
                    "required": ["venture_name", "document_type"],
                    "additionalProperties": False
                },
                "one_line_pitch": {"type": "string"},
                "problem_statement": {"type": "string"},
                "solution_overview": {"type": "string"},
                "technology_summary": {
                    "type": "object",
                    "properties": {
                        "core_technology": {"type": "string"},
                        "ip_status": {"type": "string"},
                        "development_stage": {
                            "type": "string",
                            "enum": ["concept", "proof of concept", "prototype", "minimum viable product", "market ready", "scaling"]
                        },
                        "trl_level": {"type": ["integer", "null"], "minimum": 1, "maximum": 9},
                        "key_innovations": {"type": "array", "items": {"type": "string"}, "minItems": 0}
                    },
                    "required": ["core_technology", "development_stage"],
                    "additionalProperties": False
                },
                "market_opportunity": {
                    "type": "object",
                    "properties": {
                        "target_market_size": {"type": "string"},
                        "target_customers": {"type": "array", "items": {"type": "string"}, "minItems": 0},
                        "competitive_landscape": {"type": "string"},
                        "go_to_market_strategy": {"type": "string"},
                        "revenue_model": {"type": "string"}
                    },
                    "required": ["target_market_size", "competitive_landscape"],
                    "additionalProperties": False
                },
                "team_composition": {
                    "type": "object",
                    "properties": {
                        "founders": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "name": {"type": "string"},
                                    "role": {"type": "string"},
                                    "background": {"type": "string"},
                                    "usyd_affiliation": {"type": "string"}
                                },
                                "required": ["name", "role"],
                                "additionalProperties": False
                            },
                            "minItems": 0
                        },
                        "key_team_gaps": {"type": "array", "items": {"type": "string"}, "minItems": 0},
                        "advisors": {"type": "array", "items": {"type": "string"}, "minItems": 0}
                    },
                    "required": ["founders"],
                    "additionalProperties": False
                },
                "current_stage": {
                    "type": "object",
                    "properties": {
                        "funding_status": {"type": "string"},
                        "current_runway": {"type": "string"},
                        "key_milestones_achieved": {"type": "array", "items": {"type": "string"}, "minItems": 0},
                        "upcoming_milestones": {"type": "array", "items": {"type": "string"}, "minItems": 0},
                        "traction_metrics": {"type": "array", "items": {"type": "string"}, "minItems": 0}
                    },
                    "required": ["funding_status"],
                    "additionalProperties": False
                },
                "industry_sectors": {"type": "array", "items": {"type": "string"}, "minItems": 0},
                "impact_potential": {
                    "type": "object",
                    "properties": {
                        "impact_thesis": {"type": "string"},
                        "primary_impact_areas": {"type": "array", "items": {"type": "string"}, "minItems": 0},
                        "alignment_with_sdgs": {"type": "array", "items": {"type": "string"}, "minItems": 0},
                        "potential_scale_of_impact": {"type": "string"}
                    },
                    "required": ["impact_thesis"],
                    "additionalProperties": False
                },
                "mentorship_needs": {
                    "type": "object",
                    "properties": {
                        "business_strategy": {
                            "type": "object",
                            "properties": {
                                "need_level": {"type": "string", "enum": ["critical", "high", "medium", "low", "none"]},
                                "specific_areas": {"type": "array", "items": {"type": "string"}, "minItems": 0}
                            },
                            "required": ["need_level"],
                            "additionalProperties": False
                        },
                        "technical_expertise": {
                            "type": "object",
                            "properties": {
                                "need_level": {"type": "string", "enum": ["critical", "high", "medium", "low", "none"]},
                                "specific_areas": {"type": "array", "items": {"type": "string"}, "minItems": 0}
                            },
                            "required": ["need_level"],
                            "additionalProperties": False
                        },
                        "market_access": {
                            "type": "object",
                            "properties": {
                                "need_level": {"type": "string", "enum": ["critical", "high", "medium", "low", "none"]},
                                "specific_areas": {"type": "array", "items": {"type": "string"}, "minItems": 0}
                            },
                            "required": ["need_level"],
                            "additionalProperties": False
                        },
                        "fundraising": {
                            "type": "object",
                            "properties": {
                                "need_level": {"type": "string", "enum": ["critical", "high", "medium", "low", "none"]},
                                "specific_areas": {"type": "array", "items": {"type": "string"}, "minItems": 0}
                            },
                            "required": ["need_level"],
                            "additionalProperties": False
                        },
                        "team_building": {
                            "type": "object",
                            "properties": {
                                "need_level": {"type": "string", "enum": ["critical", "high", "medium", "low", "none"]},
                                "specific_areas": {"type": "array", "items": {"type": "string"}, "minItems": 0}
                            },
                            "required": ["need_level"],
                            "additionalProperties": False
                        },
                        "regulatory_compliance": {
                            "type": "object",
                            "properties": {
                                "need_level": {"type": "string", "enum": ["critical", "high", "medium", "low", "none"]},
                                "specific_areas": {"type": "array", "items": {"type": "string"}, "minItems": 0}
                            },
                            "required": ["need_level"],
                            "additionalProperties": False
                        }
                    },
                    "required": ["business_strategy", "technical_expertise", "market_access", "fundraising"],
                    "additionalProperties": False
                },
                "support_requirements": {
                    "type": "object",
                    "properties": {
                        "introductions_needed": {"type": "array", "items": {"type": "string"}, "minItems": 0},
                        "resources_needed": {"type": "array", "items": {"type": "string"}, "minItems": 0},
                        "key_challenges": {"type": "array", "items": {"type": "string"}, "minItems": 0},
                        "preferred_mentor_attributes": {"type": "array", "items": {"type": "string"}, "minItems": 0},
                        "mentorship_frequency": {"type": "string", "enum": ["weekly", "biweekly", "monthly", "quarterly", "as needed"]},
                        "mentorship_duration": {"type": "string", "enum": ["short-term (1-3 months)", "medium-term (3-6 months)", "long-term (6+ months)"]}
                    },
                    "required": ["key_challenges", "mentorship_frequency"],
                    "additionalProperties": False
                },
                "university_connection": {
                    "type": "object",
                    "properties": {
                        "connection_type": {"type": "string", "enum": ["student-founded", "faculty-founded", "research-spinout", "alumni-founded", "partnership", "other"]},
                        "university_resources_utilized": {"type": "array", "items": {"type": "string"}, "minItems": 0},
                        "university_stakeholders": {"type": "array", "items": {"type": "string"}, "minItems": 0}
                    },
                    "required": ["connection_type"],
                    "additionalProperties": False
                }
            },
            "required": [
                "metadata", "one_line_pitch", "problem_statement", "solution_overview",
                "technology_summary", "market_opportunity", "team_composition", "current_stage",
                "industry_sectors", "impact_potential", "mentorship_needs", "support_requirements",
                "university_connection"
            ],
            "additionalProperties": False
        }
    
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

    def trim_content_intelligently(self, text: str, max_length: Optional[int] = None) -> str:
        """
        Trims content intelligently to fit within context window.
        Tries to keep complete paragraphs when possible.
        """
        if max_length is None:
            max_length = self.max_context_size
            
        if len(text) <= max_length:
            return text
        
        # Find a good paragraph break to trim at
        trim_point = max_length
        
        # Find the last paragraph break before the max length
        last_para_break = text[:max_length].rfind("\n\n")
        if last_para_break > max_length * 0.8:  # Only use paragraph break if it's not too far back
            trim_point = last_para_break
        else:
            # Find the last sentence break
            last_sentence_break = max([
                text[:max_length].rfind(". "),
                text[:max_length].rfind(".\n"),
                text[:max_length].rfind("? "),
                text[:max_length].rfind("?\n"),
                text[:max_length].rfind("! "),
                text[:max_length].rfind("!\n")
            ])
            if last_sentence_break > max_length * 0.9:  # Only use sentence break if it's not too far back
                trim_point = last_sentence_break + 1  # Include the period
        
        trimmed = text[:trim_point]
        
        # Add a note that content was trimmed
        trimmed += "\n\n[NOTE: Content was trimmed to fit within processing limits. Approximately "
        trimmed += f"{int((len(text) - len(trimmed)) / len(text) * 100)}% of the original content was removed.]"
        
        logger.info(f"Content trimmed from {len(text)} to {len(trimmed)} characters")
        return trimmed

    def call_openai_with_o3_schema(
        self,
        system_prompt: str,
        user_content: str,
        schema: Dict[str, Any],
        venture_name: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str], str]:
        """
        Calls the OpenAI API using o3 reasoning model with structured schema via function calling.
        
        Returns:
            - Parsed JSON data (Dict) or None on failure.
            - Error message (str) or None on success.
            - Model used (str).
        """
        current_model = self.primary_model
        tool_name = "extract_venture_data"
        
        # Construct the tool definition from the schema
        tools = [
            {
                "type": "function",
                "function": {
                    "name": tool_name,
                    "description": f"Extract venture information according to the provided schema for alumni matching. Venture: {venture_name}",
                    "parameters": schema
                }
            }
        ]

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content}
        ]

        last_error = None
        for attempt in range(self.max_retries + 1):
            try:
                logger.info(f"Attempt {attempt+1} using {current_model} reasoning model for {venture_name}")
                
                # Use o3 reasoning model with schema-based function calling
                response = self.client.chat.completions.create(
                    model=current_model,
                    messages=messages,
                    tools=tools,
                    tool_choice={"type": "function", "function": {"name": tool_name}},
                    # Note: o3 doesn't use temperature parameter - uses reasoning approach
                    max_completion_tokens=self.max_completion_tokens,
                    timeout=self.request_timeout,
                )

                # Process the response
                response_message = response.choices[0].message
                if response_message.tool_calls:
                    tool_call = response_message.tool_calls[0]
                    if tool_call.function.name == tool_name:
                        function_args = tool_call.function.arguments
                        try:
                            parsed_data = json.loads(function_args)
                            logger.info(f"Successfully extracted structured data for {venture_name} using {current_model}")
                            return parsed_data, None, current_model
                        except json.JSONDecodeError as json_err:
                            last_error = f"API returned invalid JSON in tool arguments: {json_err}. Arguments: '{function_args[:200]}...'"
                            logger.error(last_error)
                            break
                    else:
                        last_error = f"API responded with unexpected tool call: {tool_call.function.name}"
                        logger.error(last_error)
                        break
                else:
                    last_error = "API response did not contain the expected tool call."
                    logger.warning(f"{last_error} Response content: {response_message.content}")
                    break

            except openai.APITimeoutError as e:
                last_error = f"OpenAI API request timed out: {e}"
                logger.warning(f"{last_error}. Retrying in {self.retry_delay}s...")
            except openai.RateLimitError as e:
                last_error = f"OpenAI API rate limit exceeded: {e}"
                logger.warning(f"{last_error}. Retrying in {self.retry_delay}s...")
            except openai.APIConnectionError as e:
                last_error = f"OpenAI API connection error: {e}"
                logger.warning(f"{last_error}. Retrying in {self.retry_delay}s...")
            except openai.APIStatusError as e:
                if e.status_code == 404 and current_model == self.primary_model:
                    logger.warning(f"Model {current_model} not found (404). Switching to fallback {self.fallback_model}.")
                    current_model = self.fallback_model
                    continue  # Retry immediately with fallback
                else:
                    last_error = f"OpenAI API status error: {e.status_code} - {e.response.text}"
                    logger.error(last_error)
                    break
            except Exception as e:
                last_error = f"Unexpected error during OpenAI API call: {e}"
                logger.error(last_error, exc_info=True)
                break

            if attempt < self.max_retries:
                time.sleep(self.retry_delay)
            else:
                logger.error(f"Max retries ({self.max_retries}) reached for {venture_name}")

        return None, last_error, current_model

    def get_o3_system_prompt(self) -> str:
        """Returns the optimized system prompt for o3 reasoning model."""
        return """You are an expert Alumni Matching Coordinator at the University of Sydney tasked with creating comprehensive venture profiles to facilitate matching with alumni mentors and advisors. 

Your task is to extract information from the provided venture documentation and structure it according to the schema provided via function calling, focusing on the venture's needs, team composition, technology, and potential areas for alumni support.

Critical requirements:
- Ensure all details are factually accurate and drawn directly from the source material
- Use Australian English (en_au) throughout
- Double check to confirm you've not missed any details and that all details are identical to those in the original source files
- Pay special attention to technical specifications, industry sectors, and mentorship needs
- If information is not available in the source material, use reasonable defaults or mark as unknown
- Focus on extracting information that will help match ventures with appropriate alumni mentors

The reasoning capabilities of this model should be used to:
1. Carefully analyze the venture documentation for key information
2. Identify potential gaps in the provided information
3. Make reasonable inferences about mentorship needs based on the venture's stage and challenges
4. Ensure the extracted information is comprehensive and actionable for alumni matching

Extract the information using the provided function to structure your analysis according to the alumni matching schema."""

    def create_profile_from_documents(self, documents: List[Dict], venture_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Create a single venture profile from multiple documents using o3 reasoning model.
        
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
            
            # Check if content needs trimming
            original_length = len(merged_content)
            if original_length > self.max_context_size:
                logger.info(f"Trimming merged content ({original_length} chars) to fit context window")
                merged_content = self.trim_content_intelligently(merged_content)
            
            # Create a single profile from the merged content using o3
            profile = self.create_profile_from_text(merged_content, venture_name)
            
            # Add metadata about source documents
            if profile:
                profile['metadata']['source_documents'] = document_sources
                profile['metadata']['document_count'] = len(document_sources)
                profile['metadata']['original_content_length'] = original_length
                profile['metadata']['processed_content_length'] = len(merged_content)
                
            return profile
            
        except Exception as e:
            logger.error(f"Error creating profile from documents: {str(e)}")
            raise

    def create_profile_from_text(self, text: str, venture_name: str = None) -> Dict[str, Any]:
        """Create a structured venture profile using o3 reasoning model with schema-based extraction."""
        
        # Trim content if necessary
        original_length = len(text)
        if original_length > self.max_context_size:
            logger.info(f"Trimming content from {original_length} to fit context window")
            text = self.trim_content_intelligently(text)
        
        # Get o3-optimized system prompt
        system_prompt = self.get_o3_system_prompt()
        
        # Enhanced user prompt for o3 reasoning
        user_prompt = f"""
        Venture Analysis Request:
        
        Venture Name: {venture_name or 'To be determined from content'}
        
        Source Documentation:
        {text}
        
        Instructions:
        Please use your reasoning capabilities to thoroughly analyze this venture documentation and extract comprehensive information for alumni matching purposes. Focus on:
        
        1. Identifying the core venture details (name, pitch, problem, solution)
        2. Understanding the technology and its development stage
        3. Analyzing the market opportunity and competitive landscape
        4. Assessing the team composition and identifying gaps
        5. Determining current stage and funding status
        6. Evaluating mentorship needs across different categories
        7. Understanding the university connection and support requirements
        
        Use the provided function to structure your analysis according to the alumni matching schema.
        """
        
        try:
            # Call o3 with structured schema
            structured_data, error_msg, model_used = self.call_openai_with_o3_schema(
                system_prompt=system_prompt,
                user_content=user_prompt,
                schema=self.alumni_matching_schema,
                venture_name=venture_name or "Unknown"
            )
            
            if structured_data:
                # Enhanced metadata for o3 processing
                if 'metadata' not in structured_data:
                    structured_data['metadata'] = {}
                
                structured_data['metadata'].update({
                    'venture_name': venture_name or structured_data['metadata'].get('venture_name', 'Not specified'),
                    'document_type': 'alumni_matching_profile',
                    'date_prepared': datetime.now().strftime('%Y-%m-%d'),
                    'prepared_by': 'o3 Reasoning Model Profile Creator',
                    'analysis_version': '3.0',
                    'processing_model': model_used,
                    'content_length_processed': len(text),
                    'original_content_length': original_length,
                    'reasoning_model_used': True
                })
                
                # Generate venture_id
                structured_data['id'] = create_venture_id(structured_data)
                
                logger.info(f"Successfully created o3-powered profile for: {structured_data['metadata']['venture_name']}")
                return structured_data
            else:
                logger.error(f"o3 processing failed: {error_msg}")
                return self._create_enhanced_fallback_profile(venture_name, text, error_msg)
                
        except Exception as e:
            logger.error(f"Error in o3 profile creation: {str(e)}")
            return self._create_enhanced_fallback_profile(venture_name, text, str(e))

    def _create_enhanced_fallback_profile(self, venture_name: str, text: str, error_msg: str = None) -> Dict[str, Any]:
        """Create an enhanced fallback profile when o3 processing fails."""
        
        # Try to extract basic information from text
        basic_info = self._extract_basic_info_from_text(text, venture_name)
        
        profile = {
            'metadata': {
                'venture_name': venture_name or basic_info.get('name', 'Not specified'),
                'document_type': 'alumni_matching_profile',
                'date_prepared': datetime.now().strftime('%Y-%m-%d'),
                'prepared_by': 'Fallback Profile Creator',
                'analysis_version': '3.0',
                'processing_status': 'fallback',
                'processing_error': error_msg
            },
            'one_line_pitch': basic_info.get('pitch', 'Profile generated from document analysis (fallback mode)'),
            'problem_statement': basic_info.get('problem', 'Problem statement extracted from source documents'),
            'solution_overview': basic_info.get('solution', 'Solution overview based on available documentation'),
            'technology_summary': {
                'core_technology': basic_info.get('technology', 'Technology details available in source documents'),
                'development_stage': 'concept',
                'key_innovations': []
            },
            'market_opportunity': {
                'target_market_size': 'Market analysis available in source documents',
                'target_customers': [],
                'competitive_landscape': 'Competitive analysis available in source documents'
            },
            'team_composition': {'founders': []},
            'current_stage': {'funding_status': 'Information available in source documents'},
            'industry_sectors': [],
            'impact_potential': {'impact_thesis': 'Impact potential described in source documents'},
            'mentorship_needs': {
                'business_strategy': {'need_level': 'medium'},
                'technical_expertise': {'need_level': 'medium'},
                'market_access': {'need_level': 'medium'},
                'fundraising': {'need_level': 'medium'},
                'team_building': {'need_level': 'medium'},
                'regulatory_compliance': {'need_level': 'medium'}
            },
            'support_requirements': {
                'key_challenges': ['Profile requires manual review for complete analysis', 'o3 processing failed'],
                'mentorship_frequency': 'as needed'
            },
            'university_connection': {'connection_type': 'other'}
        }
        
        profile['id'] = create_venture_id(profile)
        return profile

    def _extract_basic_info_from_text(self, text: str, venture_name: str) -> Dict[str, str]:
        """Extract basic information from text using simple heuristics."""
        
        info = {}
        text_lower = text.lower()
        
        # Try to find venture name if not provided
        if not venture_name:
            # Look for common patterns
            name_patterns = [
                r"company[:\s]+([A-Z][A-Za-z\s&]+)",
                r"startup[:\s]+([A-Z][A-Za-z\s&]+)",
                r"venture[:\s]+([A-Z][A-Za-z\s&]+)"
            ]
            for pattern in name_patterns:
                match = re.search(pattern, text)
                if match:
                    info['name'] = match.group(1).strip()
                    break
        
        # Extract basic concepts
        if 'problem' in text_lower or 'challenge' in text_lower:
            info['problem'] = 'Problem and challenges identified in source documents'
        
        if 'solution' in text_lower or 'approach' in text_lower:
            info['solution'] = 'Solution approach described in source documents'
        
        if 'technology' in text_lower or 'platform' in text_lower:
            info['technology'] = 'Technology platform detailed in source documents'
        
        # Simple pitch generation
        info['pitch'] = f"Venture profile for {venture_name or info.get('name', 'organization')} based on document analysis"
        
        return info
    
    def process_documents(self, file_paths: List[str], venture_name: str = None) -> List[Dict[str, Any]]:
        """Process multiple documents using o3 reasoning model for enhanced analysis."""
        profiles = []
        
        for file_path in file_paths:
            logger.info(f"Processing document with o3 reasoning: {os.path.basename(file_path)}")
            
            # Extract text from document
            text = self.extract_text_from_file(file_path)
            
            if not text:
                logger.warning(f"No text extracted from {file_path}")
                continue
            
            # Create profile using o3 reasoning model
            profile = self.create_profile_from_text(text, venture_name)
            
            # Ensure data_sources exists and add file information
            if 'metadata' not in profile:
                profile['metadata'] = {}
            if 'data_sources' not in profile['metadata'] or not isinstance(profile['metadata']['data_sources'], list):
                profile['metadata']['data_sources'] = []
            profile['metadata']['data_sources'].append(os.path.basename(file_path))
            profile['metadata']['source_file_path'] = file_path
            
            profiles.append(profile)
            logger.info(f"Created o3-powered profile for: {profile['metadata'].get('venture_name', 'Unknown')}")
        
        return profiles
    
    def save_profiles(self, profiles: List[Dict[str, Any]], output_dir: str) -> List[str]:
        """Save profiles with enhanced validation and o3 processing metadata."""
        os.makedirs(output_dir, exist_ok=True)
        saved_files = []
        
        for profile in profiles:
            venture_id = profile.get('id', create_venture_id(profile))
            filename = f"{venture_id}_o3_enhanced_profile.json"
            file_path = os.path.join(output_dir, filename)
            
            # Enhanced validation before saving
            errors = validate_venture_profile(profile, filename)
            if errors:
                logger.error(f"Validation errors in o3 generated profile: {errors}")
                # Still save but mark as requiring review
                profile['metadata']['validation_status'] = 'requires_review'
                profile['metadata']['validation_errors'] = errors
            else:
                profile['metadata']['validation_status'] = 'passed'
            
            # Add o3-specific metadata
            profile['metadata']['o3_reasoning_used'] = profile['metadata'].get('reasoning_model_used', False)
            profile['metadata']['schema_compliance'] = 'alumni_matching_v3'
            
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(profile, f, indent=2, ensure_ascii=False)
                saved_files.append(file_path)
                logger.info(f"Saved o3-enhanced profile to: {file_path}")

                # --- Save plain text summary ---
                txt_filename = f"{venture_id}_o3_enhanced_profile.txt"
                txt_path = os.path.join(output_dir, txt_filename)
                with open(txt_path, 'w', encoding='utf-8') as txtf:
                    txtf.write(f"Venture Name: {profile['metadata'].get('venture_name', 'N/A')}\n")
                    txtf.write(f"Date Prepared: {profile['metadata'].get('date_prepared', 'N/A')}\n")
                    txtf.write(f"Prepared By: {profile['metadata'].get('prepared_by', 'N/A')}\n\n")
                    txtf.write(f"One Line Pitch: {profile.get('one_line_pitch', 'N/A')}\n\n")
                    txtf.write(f"Problem Statement: {profile.get('problem_statement', 'N/A')}\n\n")
                    txtf.write(f"Solution Overview: {profile.get('solution_overview', 'N/A')}\n\n")
                    txtf.write(f"Technology Summary: {profile.get('technology_summary', {})}\n\n")
                    txtf.write(f"Market Opportunity: {profile.get('market_opportunity', {})}\n\n")
                    txtf.write(f"Team Composition: {profile.get('team_composition', {})}\n\n")
                    txtf.write(f"Mentorship Needs: {profile.get('mentorship_needs', {})}\n\n")
                    txtf.write(f"Support Requirements: {profile.get('support_requirements', {})}\n\n")
                    txtf.write(f"University Connection: {profile.get('university_connection', {})}\n\n")
                logger.info(f"Saved o3-enhanced profile TXT to: {txt_path}")

                # --- Also save JSON and TXT to results directory ---
                results_dir = os.path.join(os.path.dirname(os.path.dirname(output_dir)), 'results')
                os.makedirs(results_dir, exist_ok=True)
                results_json_path = os.path.join(results_dir, filename)
                results_txt_path = os.path.join(results_dir, txt_filename)
                with open(results_json_path, 'w', encoding='utf-8') as f:
                    json.dump(profile, f, indent=2, ensure_ascii=False)
                with open(results_txt_path, 'w', encoding='utf-8') as txtf:
                    with open(txt_path, 'r', encoding='utf-8') as orig_txtf:
                        txtf.write(orig_txtf.read())
                logger.info(f"Also saved o3-enhanced profile JSON and TXT to results dir: {results_json_path}, {results_txt_path}")
            except Exception as e:
                logger.error(f"Error saving profile to {file_path}: {str(e)}")
        
        return saved_files
    
    def batch_process_with_o3(self, file_paths: List[str], venture_names: List[str] = None) -> Dict[str, Any]:
        """
        Batch process multiple ventures using o3 reasoning model with comprehensive reporting.
        
        Args:
            file_paths: List of paths to venture documents
            venture_names: Optional list of venture names (should match file_paths length)
            
        Returns:
            Comprehensive processing results dictionary
        """
        if venture_names and len(venture_names) != len(file_paths):
            raise ValueError("venture_names list must match file_paths length if provided")
        
        processing_results = {
            "total_processed": 0,
            "successful_o3_calls": 0,
            "failed_o3_calls": 0,
            "fallback_profiles": 0,
            "processing_start_time": datetime.now().isoformat(),
            "results": []
        }
        
        for i, file_path in enumerate(file_paths):
            processing_results["total_processed"] += 1
            venture_name = venture_names[i] if venture_names else None
            
            try:
                logger.info(f"Processing venture {i+1}/{len(file_paths)}: {os.path.basename(file_path)}")
                
                # Extract text
                text = self.extract_text_from_file(file_path)
                if not text:
                    result = {
                        "venture_index": i,
                        "file_path": file_path,
                        "venture_name": venture_name,
                        "status": "failed",
                        "error": "No text extracted from file",
                        "processing_time": 0
                    }
                    processing_results["failed_o3_calls"] += 1
                    processing_results["results"].append(result)
                    continue
                
                # Process with o3
                start_time = time.time()
                profile = self.create_profile_from_text(text, venture_name)
                processing_time = time.time() - start_time
                
                # Determine success/failure
                if profile['metadata'].get('processing_status') == 'fallback':
                    processing_results["fallback_profiles"] += 1
                    status = "fallback"
                elif profile['metadata'].get('reasoning_model_used'):
                    processing_results["successful_o3_calls"] += 1
                    status = "success"
                else:
                    processing_results["failed_o3_calls"] += 1
                    status = "failed"
                
                result = {
                    "venture_index": i,
                    "file_path": file_path,
                    "venture_name": profile['metadata'].get('venture_name'),
                    "status": status,
                    "model_used": profile['metadata'].get('processing_model'),
                    "processing_time": processing_time,
                    "profile": profile,
                    "content_length": len(text),
                    "validation_status": profile['metadata'].get('validation_status')
                }
                
                processing_results["results"].append(result)
                
            except Exception as e:
                logger.error(f"Batch processing failed for {file_path}: {str(e)}")
                result = {
                    "venture_index": i,
                    "file_path": file_path,
                    "venture_name": venture_name,
                    "status": "error",
                    "error": str(e),
                    "processing_time": 0
                }
                processing_results["failed_o3_calls"] += 1
                processing_results["results"].append(result)
        
        processing_results["processing_end_time"] = datetime.now().isoformat()
        processing_results["total_processing_time"] = sum(r.get("processing_time", 0) for r in processing_results["results"])
        
        return processing_results
    
    def export_processing_summary(self, processing_results: Dict[str, Any], output_path: str) -> str:
        """Export a comprehensive summary of o3 processing results."""
        
        summary = {
            "processing_summary": {
                "total_ventures": processing_results["total_processed"],
                "successful_o3_extractions": processing_results["successful_o3_calls"],
                "fallback_profiles": processing_results["fallback_profiles"],
                "failed_extractions": processing_results["failed_o3_calls"],
                "success_rate": processing_results["successful_o3_calls"] / max(processing_results["total_processed"], 1) * 100,
                "processing_duration": processing_results.get("total_processing_time", 0)
            },
            "model_performance": {
                "primary_model": self.primary_model,
                "fallback_model": self.fallback_model,
                "o3_usage_count": processing_results["successful_o3_calls"],
                "fallback_usage_count": processing_results["fallback_profiles"]
            },
            "venture_details": []
        }
        
        # Add venture-specific details
        for result in processing_results["results"]:
            venture_detail = {
                "venture_name": result.get("venture_name"),
                "status": result["status"],
                "model_used": result.get("model_used"),
                "processing_time": result.get("processing_time", 0),
                "content_length": result.get("content_length", 0),
                "validation_status": result.get("validation_status")
            }
            
            if result["status"] in ["failed", "error"]:
                venture_detail["error"] = result.get("error")
            
            summary["venture_details"].append(venture_detail)
        
        # Save summary
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Processing summary saved to: {output_path}")
        return output_path