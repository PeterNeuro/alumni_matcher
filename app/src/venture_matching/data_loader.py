"""
Data loading utilities for venture profiles and mentor data.
"""

import json
import os
import pandas as pd
import logging
from typing import List, Dict, Any, Tuple
from .schemas import validate_venture_profile, validate_mentor_data, create_venture_id, create_mentor_id

logger = logging.getLogger(__name__)

def load_venture_profiles(profiles_dir: str) -> List[Dict[str, Any]]:
    """
    Load and validate venture profiles from JSON files.
    
    Args:
        profiles_dir: Directory containing venture profile JSON files
        
    Returns:
        List of validated venture profiles with IDs
    """
    if not os.path.exists(profiles_dir):
        logger.error(f"Profiles directory does not exist: {profiles_dir}")
        return []
    
    profiles = []
    validation_errors = []
    
    json_files = [f for f in os.listdir(profiles_dir) if f.endswith('.json')]
    logger.info(f"Found {len(json_files)} JSON files in {profiles_dir}")
    
    for filename in json_files:
        filepath = os.path.join(profiles_dir, filename)
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                profile_data = json.load(f)
            
            # Validate the profile
            errors = validate_venture_profile(profile_data, filename)
            if errors:
                validation_errors.extend(errors)
                logger.warning(f"Validation errors in {filename}: {errors}")
                continue
            
            # Add ID to profile
            profile_data['id'] = create_venture_id(profile_data)
            profiles.append(profile_data)
            
        except json.JSONDecodeError as e:
            error_msg = f"JSON decode error in {filename}: {e}"
            validation_errors.append(error_msg)
            logger.error(error_msg)
        except Exception as e:
            error_msg = f"Error loading {filename}: {e}"
            validation_errors.append(error_msg)
            logger.error(error_msg)
    
    # Save validation errors if any
    if validation_errors:
        error_log_path = os.path.join(os.path.dirname(profiles_dir), 'venture_validation_errors.log')
        with open(error_log_path, 'w') as f:
            for error in validation_errors:
                f.write(error + '\n')
        logger.warning(f"Validation issues found. See {error_log_path}")
    
    logger.info(f"Successfully loaded {len(profiles)} valid venture profiles.")
    return profiles

def load_mentor_data(excel_path: str) -> pd.DataFrame:
    """
    Load and validate mentor data from Excel file, mapping actual columns to expected schema and including reporting fields.
    Args:
        excel_path: Path to the Excel file containing mentor data
    Returns:
        DataFrame with validated mentor data and IDs
    """
    import re
    def normalize_id_component(s):
        return re.sub(r'[^a-z0-9_]', '', str(s).lower().replace(' ', '_')) if pd.notna(s) else ''

    if not os.path.exists(excel_path):
        logger.error(f"Mentor data file does not exist: {excel_path}")
        return pd.DataFrame()
    try:
        df = pd.read_excel(excel_path)
        logger.info(f"Raw mentor data loaded: {len(df)} rows.")
        # Map columns to expected schema and reporting fields
        column_map = {
            'First Name': 'Lead First Name',
            'Last Name': 'Lead Last Name',
            'Email': 'Email',
            'LinkedIn URL': 'Lead Linkedin Url',
            'Current Position': 'Lead Job Title',
            'Current Company': 'Company Name',
            'Industry': 'Company Industry',
            'Expertise Areas': None,
            'Years of Experience': None,
            # Reporting fields:
            'mentor_name': 'Lead Full Name',
            'mentor_company': 'Company Name',
            'mentor_position': 'Lead Job Title',
            'mentor_industry': 'Company Industry',
        }
        records = []
        for idx, row in df.iterrows():
            email = row.get('Email', '')
            if not isinstance(email, str) or not email.strip():
                continue
            mentor_row = {}
            for target_col, source_col in column_map.items():
                if source_col is None:
                    mentor_row[target_col] = ''
                else:
                    mentor_row[target_col] = row.get(source_col, '') if pd.notna(row.get(source_col, '')) else ''
            # Add mentor_id in the correct format
            first = normalize_id_component(mentor_row['First Name'])
            last = normalize_id_component(mentor_row['Last Name'])
            company = normalize_id_component(mentor_row['Current Company'])
            mentor_row['mentor_id'] = f"{first}_{last}_{company}"
            records.append(mentor_row)
        valid_df = pd.DataFrame(records)
        initial_count = len(valid_df)
        valid_df = valid_df.drop_duplicates(subset=['mentor_id'], keep='first')
        final_count = len(valid_df)
        if initial_count != final_count:
            logger.info(f"Removed {initial_count - final_count} duplicate mentor records.")
        logger.info(f"Processed {len(valid_df)} valid mentor records.")
        return valid_df
    except Exception as e:
        logger.error(f"Error loading mentor data: {e}")
        return pd.DataFrame()

def prepare_venture_text(profile: Dict[str, Any]) -> str:
    """
    Prepare text representation of a venture profile for embedding.
    
    Args:
        profile: Venture profile dictionary
        
    Returns:
        Text representation of the venture
    """
    def get_str(data: Dict[str, Any], key: str, default: str = "") -> str:
        """Safely get string value from dictionary."""
        value = data.get(key, default)
        return str(value) if value is not None else default
    
    # Extract key information
    venture_name = get_str(profile.get('metadata', {}), 'venture_name')
    pitch = get_str(profile, 'one_line_pitch')
    problem = get_str(profile, 'problem_statement')
    solution = get_str(profile, 'solution_overview')
    
    # Technology information
    tech_summary = profile.get('technology_summary', {})
    if tech_summary:
        core_tech = get_str(tech_summary, 'core_technology')
        dev_stage = get_str(tech_summary, 'development_stage')
        innovations = tech_summary.get('key_innovations', [])
        innovations_text = ', '.join(innovations) if innovations else ""
    else:
        core_tech = dev_stage = innovations_text = ""
    
    # Market information
    market_opp = profile.get('market_opportunity', {})
    if market_opp:
        target_market = get_str(market_opp, 'target_market_size')
        customers = market_opp.get('target_customers', [])
        customers_text = ', '.join(customers) if customers else ""
        revenue_model = get_str(market_opp, 'revenue_model')
    else:
        target_market = customers_text = revenue_model = ""
    
    # Team information
    team_comp = profile.get('team_composition', {})
    team_text = ""
    if team_comp and 'founders' in team_comp:
        founders = team_comp['founders']
        team_parts = []
        for founder in founders:
            name = get_str(founder, 'name')
            role = get_str(founder, 'role')
            background = get_str(founder, 'background')
            if name or role or background:
                team_parts.append(f"{name} ({role}): {background}")
        team_text = '; '.join(team_parts)
    
    # Combine all information
    text_parts = [
        f"Venture: {venture_name}",
        f"Pitch: {pitch}",
        f"Problem: {problem}",
        f"Solution: {solution}"
    ]
    
    if core_tech:
        text_parts.append(f"Technology: {core_tech}")
    if dev_stage:
        text_parts.append(f"Development Stage: {dev_stage}")
    if innovations_text:
        text_parts.append(f"Innovations: {innovations_text}")
    if target_market:
        text_parts.append(f"Market: {target_market}")
    if customers_text:
        text_parts.append(f"Customers: {customers_text}")
    if revenue_model:
        text_parts.append(f"Revenue Model: {revenue_model}")
    if team_text:
        text_parts.append(f"Team: {team_text}")
    
    return ' | '.join(text_parts)

def prepare_mentor_text(mentor_row: pd.Series) -> str:
    """
    Prepare text representation of a mentor for embedding.
    
    Args:
        mentor_row: Pandas Series containing mentor data
        
    Returns:
        Text representation of the mentor
    """
    def get_series_str(series: pd.Series, key: str, default: str = "") -> str:
        """Safely get string value from pandas Series."""
        if key in series and pd.notna(series[key]):
            return str(series[key]).strip()
        return default
    
    # Extract key information
    name = f"{get_series_str(mentor_row, 'First Name')} {get_series_str(mentor_row, 'Last Name')}"
    position = get_series_str(mentor_row, 'Current Position')
    company = get_series_str(mentor_row, 'Current Company')
    industry = get_series_str(mentor_row, 'Industry')
    expertise = get_series_str(mentor_row, 'Expertise Areas')
    experience = get_series_str(mentor_row, 'Years of Experience')
    
    # Optional fields
    previous_positions = get_series_str(mentor_row, 'Previous Positions')
    education = get_series_str(mentor_row, 'Education')
    skills = get_series_str(mentor_row, 'Skills')
    bio = get_series_str(mentor_row, 'Bio')
    
    # Combine information
    text_parts = [
        f"Name: {name}",
        f"Position: {position} at {company}",
        f"Industry: {industry}",
        f"Expertise: {expertise}",
        f"Experience: {experience} years"
    ]
    
    if previous_positions:
        text_parts.append(f"Previous: {previous_positions}")
    if education:
        text_parts.append(f"Education: {education}")
    if skills:
        text_parts.append(f"Skills: {skills}")
    if bio:
        text_parts.append(f"Bio: {bio}")
    
    return ' | '.join(text_parts)

