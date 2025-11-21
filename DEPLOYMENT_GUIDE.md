# Venture-Mentor Matching Flask App - Deployment Guide

## Overview

This Flask application implements the venture-mentor matching workflow from your Jupyter notebooks. It provides a web interface for investment managers and commercialization managers to upload venture profiles and mentor data, then generates AI-powered matching recommendations.

## Features

- **Web Interface**: Clean, professional interface for file uploads
- **File Processing**: Supports multiple JSON venture files and Excel mentor data
- **AI Matching**: Implements the complete workflow:
  1. Data loading and validation
  2. Embedding generation using OpenAI API
  3. Semantic similarity matching
  4. AI-powered alignment scoring
  5. Report generation and dashboard creation
- **Results Download**: Provides downloadable reports and visualizations
- **Error Handling**: Comprehensive error handling and user feedback

## Prerequisites

- Python 3.11+
- OpenAI API key
- AWS account (for deployment)

## Local Testing

1. **Install Dependencies**:
   ```bash
   cd app/src
   pip install -r requirements.txt
   ```

2. **Set Environment Variables**:
   ```bash
   export OPENAI_API_KEY="your-openai-api-key-here"
   ```

3. **Run the Application**:
   ```bash
   python app.py
   ```

4. **Access the Application**:
   - Open browser to `http://localhost:8000`
   - Use the health check endpoint: `http://localhost:8000/api/health`

## File Structure

```
venture_matching_app/
├── app/
│   ├── src/
│   │   ├── app.py                 # Main Flask application
│   │   ├── requirements.txt       # Python dependencies
│   │   └── venture_matching/      # Core workflow package
│   │       ├── __init__.py
│   │       ├── config.py          # Configuration management
│   │       ├── schemas.py         # Data validation
│   │       ├── data_loader.py     # Data loading utilities
│   │       ├── embeddings.py      # Embedding generation
│   │       ├── matching.py        # Matching and AI alignment
│   │       └── workflow.py        # Main workflow orchestrator
│   ├── Dockerfile                 # Docker configuration
│   └── docker-compose.yaml        # Docker Compose setup
├── .github/                       # GitHub Actions (if needed)
├── tf/                           # Terraform files (if needed)
└── README.md
```

## API Endpoints

- `GET /` - Main web interface
- `POST /api/match` - Process venture-mentor matching
- `GET /api/download/<timestamp>/<filename>` - Download result files
- `GET /api/health` - Health check endpoint

## Input File Formats

### Venture Profiles (JSON)
```json
{
  "metadata": {
    "venture_name": "Company Name",
    "document_type": "venture_profile",
    "date_prepared": "2025-01-15",
    "prepared_by": "Investment Manager"
  },
  "one_line_pitch": "Brief description of the venture",
  "problem_statement": "Problem being solved",
  "solution_overview": "How the solution works",
  "technology_summary": {
    "core_technology": "Key technologies used",
    "ip_status": "Patent status",
    "development_stage": "Current stage",
    "key_innovations": ["Innovation 1", "Innovation 2"]
  },
  "market_opportunity": {
    "target_market_size": "Market size information",
    "target_customers": ["Customer type 1", "Customer type 2"],
    "competitive_landscape": "Competition analysis",
    "revenue_model": "How revenue is generated"
  }
}
```

### Mentor Data (Excel)
Required columns:
- First Name, Last Name, Email
- LinkedIn URL, Current Position, Current Company
- Industry, Expertise Areas, Years of Experience
- Previous Positions, Education, Skills, Location

## AWS Deployment

1. **Replace in Local Repository**:
   - Copy the entire `app/` folder to your local repository
   - Replace the existing boilerplate files

2. **Configure Environment Variables**:
   - Set `OPENAI_API_KEY` in your AWS deployment environment
   - Ensure the app can access the OpenAI API

3. **Deploy Using Your Existing AWS Setup**:
   - Follow your standard AWS deployment process
   - The app listens on `0.0.0.0:8000` and supports CORS

## Usage Instructions

1. **Access the Web Interface**: Navigate to your deployed URL
2. **Upload Venture Profiles**: Select one or more JSON files containing venture profiles
3. **Upload Mentor Data**: Select an Excel file with mentor information
4. **Start Matching**: Click "Start Matching Process"
5. **Download Results**: Once processing is complete, download the generated reports

## Output Files

The system generates several output files:
- **Semantic Match Report**: Initial similarity-based matches
- **AI Alignment Report**: Detailed AI-scored alignments with rationales
- **Individual Venture Reports**: Markdown reports for each venture
- **Dashboard**: HTML visualization of results

## Troubleshooting

### Common Issues

1. **OpenAI API Errors**: Ensure your API key is valid and has sufficient credits
2. **File Format Errors**: Verify JSON files are valid and Excel files have required columns
3. **Memory Issues**: For large datasets, consider processing in batches

### Logs

The application logs important events and errors. Check the console output for debugging information.

## Support

For technical issues or questions about the matching algorithm, refer to the original Jupyter notebooks or contact the development team.

## Security Notes

- The application handles file uploads securely using werkzeug
- Temporary files are cleaned up after processing
- CORS is enabled for frontend-backend interaction
- Input validation is performed on all uploaded data

---

**Note**: This application implements the exact workflow from your Jupyter notebooks, including the 5-phase methodology described in your final report. The core matching logic, embedding generation, and AI alignment scoring remain unchanged from your original implementation.

