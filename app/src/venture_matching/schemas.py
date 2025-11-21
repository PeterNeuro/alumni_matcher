"""
Validation schemas for venture profiles and mentor data.
"""

from typing import Dict, Any, List
from jsonschema import ValidationError, validate

# Venture profile JSON schema
VENTURE_SCHEMA = {
    "type": "object",
    "required": ["metadata", "one_line_pitch", "problem_statement", "solution_overview"],
    "properties": {
        "metadata": {
            "type": "object",
            "required": ["venture_name"],
            "properties": {
                "venture_name": {"type": "string", "minLength": 1},
                "document_type": {"type": "string"},
                "date_prepared": {"type": "string"},
                "prepared_by": {"type": "string"},
                "analysis_version": {"type": "string"}
            },
            "additionalProperties": True
        },
        "one_line_pitch": {"type": "string", "minLength": 1},
        "problem_statement": {"type": "string", "minLength": 1},
        "solution_overview": {"type": "string", "minLength": 1},
        "technology_summary": {
            "type": ["object", "null"],
            "properties": {
                "core_technology": {"type": "string"},
                "ip_status": {"type": ["string", "null"]},
                "development_stage": {"type": "string"},
                "key_innovations": {"type": "array", "items": {"type": "string"}}
            },
            "additionalProperties": True
        },
        "market_opportunity": {
            "type": ["object", "null"],
            "properties": {
                "target_market_size": {"type": "string"},
                "target_customers": {"type": "array", "items": {"type": "string"}},
                "competitive_landscape": {"type": "string"},
                "revenue_model": {"type": "string"}
            },
            "additionalProperties": True
        },
        "team_composition": {
            "type": ["object", "null"],
            "properties": {
                "founders": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "role": {"type": "string"},
                            "background": {"type": "string"},
                            "usyd_affiliation": {"type": ["string", "null"]}
                        },
                        "additionalProperties": True
                    }
                }
            },
            "additionalProperties": True
        }
    },
    "additionalProperties": True
}

# Required mentor data fields
MENTOR_REQUIRED_FIELDS = [
    'First Name', 'Last Name', 'Email', 'LinkedIn URL',
    'Current Position', 'Current Company', 'Industry',
    'Expertise Areas', 'Years of Experience'
]

# Optional mentor data fields
MENTOR_OPTIONAL_FIELDS = [
    'Previous Positions', 'Education', 'Skills', 'Location',
    'Availability', 'Mentoring Preferences', 'Bio'
]

def validate_venture_profile(profile_data: Dict[str, Any], filename: str = "") -> List[str]:
    """
    Validate a venture profile against the schema.
    
    Args:
        profile_data: The venture profile data to validate
        filename: Optional filename for error reporting
        
    Returns:
        List of validation error messages (empty if valid)
    """
    errors = []
    
    try:
        validate(instance=profile_data, schema=VENTURE_SCHEMA)
    except ValidationError as e:
        error_msg = f"File: {filename}, Path: {e.absolute_path}, Message: {e.message}"
        errors.append(error_msg)
    except Exception as e:
        errors.append(f"File: {filename}, Unexpected validation error: {str(e)}")
    
    return errors

def validate_mentor_data(mentor_row: Dict[str, Any], row_index: int) -> List[str]:
    """
    Validate mentor data row.
    
    Args:
        mentor_row: Dictionary containing mentor data
        row_index: Row index for error reporting
        
    Returns:
        List of validation error messages (empty if valid)
    """
    errors = []
    
    # Check required fields
    for field in MENTOR_REQUIRED_FIELDS:
        if field not in mentor_row or not mentor_row[field] or str(mentor_row[field]).strip() == '':
            errors.append(f"Row {row_index}: Missing or empty required field '{field}'")
    
    # Check email format (basic validation)
    if 'Email' in mentor_row and mentor_row['Email']:
        email = str(mentor_row['Email']).strip()
        if '@' not in email or '.' not in email:
            errors.append(f"Row {row_index}: Invalid email format '{email}'")
    
    return errors

def create_venture_id(profile_data: Dict[str, Any]) -> str:
    """
    Create a unique ID for a venture profile.
    
    Args:
        profile_data: The venture profile data
        
    Returns:
        Unique venture ID
    """
    venture_name = profile_data.get('metadata', {}).get('venture_name', 'Unknown')
    # Clean the name for use as ID
    venture_id = venture_name.replace(' ', '_').replace('/', '_').replace('\\', '_')
    return venture_id

def create_mentor_id(mentor_row: Dict[str, Any]) -> str:
    """
    Create a unique ID for a mentor.
    
    Args:
        mentor_row: Dictionary containing mentor data
        
    Returns:
        Unique mentor ID
    """
    first_name = str(mentor_row.get('First Name', '')).strip()
    last_name = str(mentor_row.get('Last Name', '')).strip()
    company = str(mentor_row.get('Current Company', '')).strip()
    
    # Create ID from name and company
    mentor_id = f"{first_name}_{last_name}_{company}".replace(' ', '_').replace('/', '_').replace('\\', '_')
    return mentor_id

