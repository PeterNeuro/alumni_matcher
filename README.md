# Venture-Mentor Matching System (Vercel Deployment)

A Flask web application that implements AI-powered venture-mentor matching for investment managers and commercialization managers.

**This is the Vercel-compatible version** of the application, adapted for serverless deployment. For the original AWS deployment version, see the parent `roi-drafter` directory.

## Quick Start

### Local Testing

1. **Set up environment**:
   ```bash
   pip install -r requirements.txt
   export OPENAI_API_KEY="your-api-key"
   ```

2. **Run the application**:
   ```bash
   cd api
   python app.py
   ```

3. **Access the web interface**:
   - Open `http://localhost:8000` in your browser
   - Upload venture JSON files and mentor Excel file
   - Click "Start Matching Process"

### Deploy to Vercel

See `VERCEL_DEPLOYMENT.md` for complete deployment instructions.

## System Architecture

This application reconstructs the complete workflow from your Jupyter notebooks:

### Core Components

1. **Data Loading** (`data_loader.py`)
   - Loads and validates venture profiles from JSON files
   - Processes mentor data from Excel files
   - Implements data cleaning and standardization

2. **Embedding Generation** (`embeddings.py`)
   - Uses OpenAI's text-embedding-3-small model
   - Generates semantic embeddings for ventures and mentors
   - Implements caching and batch processing

3. **Semantic Matching** (`matching.py`)
   - Computes cosine similarity between embeddings
   - Generates initial candidate matches
   - Implements the semantic matching algorithm

4. **AI Alignment Scoring** (`matching.py`)
   - Uses GPT-3.5-turbo for detailed alignment analysis
   - Scores matches across multiple dimensions
   - Identifies VIM (Very Important Match) candidates

5. **Report Generation** (`matching.py`)
   - Creates detailed match reports in Markdown format
   - Generates interactive HTML dashboards
   - Provides downloadable results

### Workflow Process

1. **Data Aggregation & Preparation**
   - Load venture profiles and mentor data
   - Validate data structure and completeness
   - Clean and standardize text fields

2. **Semantic Understanding via Embeddings**
   - Generate embeddings for venture descriptions
   - Generate embeddings for mentor profiles
   - Cache embeddings for efficiency

3. **Initial Candidate Identification**
   - Compute cosine similarity between all venture-mentor pairs
   - Rank matches by semantic similarity
   - Filter top candidates for detailed analysis

4. **Granular AI-Powered Alignment & VIM Scoring**
   - Use GPT-3.5-turbo to analyze top matches
   - Score across dimensions: industry alignment, expertise match, network value, stage appropriateness
   - Identify exceptional matches (VIM status)

5. **Generation of Actionable Deliverables**
   - Create individual venture reports
   - Generate summary dashboards
   - Provide downloadable results

## File Formats

### Venture Profiles (JSON)
Each venture should be a JSON file with the following structure:
- `metadata`: Basic information about the venture
- `one_line_pitch`: Brief description
- `problem_statement`: Problem being solved
- `solution_overview`: Solution description
- `technology_summary`: Technical details and IP status
- `market_opportunity`: Market analysis and business model

### Mentor Data (Excel)
Excel file with columns for mentor information:
- Personal details (name, email, LinkedIn)
- Professional information (position, company, industry)
- Expertise and experience details
- Education and skills

## API Reference

- `GET /` - Web interface
- `POST /api/match` - Process matching (multipart/form-data)
- `GET /api/download/<timestamp>/<filename>` - Download results
- `GET /api/health` - Health check

## Configuration

The system uses environment variables for configuration:
- `OPENAI_API_KEY`: Required for embedding generation and AI scoring
- Flask runs on `0.0.0.0:8000` by default

## Development

### Testing
Run the test suite:
```bash
python test_workflow.py
```

### Adding Features
The modular design allows easy extension:
- Add new matching algorithms in `matching.py`
- Extend data validation in `schemas.py`
- Add new output formats in report generation

## Deployment

### Vercel Deployment (This Version)

This version is configured for Vercel serverless deployment. See `VERCEL_DEPLOYMENT.md` for detailed deployment instructions.

**Quick Deploy:**
1. Push to GitHub repository
2. Import to Vercel dashboard
3. Set `OPENAI_API_KEY` environment variable
4. Deploy

### AWS Deployment (Original Version)

For AWS deployment, see the original `roi-drafter` directory and `DEPLOYMENT_GUIDE.md`.

## License

This application implements the proprietary venture-mentor matching methodology developed for the University of Sydney.

---

Built with Flask, OpenAI API, and modern web technologies.

