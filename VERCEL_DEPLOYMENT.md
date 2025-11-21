# Vercel Deployment Guide

This is the Vercel-compatible version of the Venture-Mentor Matching Flask app. This guide will walk you through deploying the application to Vercel for testing purposes.

## Prerequisites

1. **Vercel Account**: Sign up at [vercel.com](https://vercel.com)
2. **Vercel CLI** (optional): Install with `npm install -g vercel`
3. **OpenAI API Key**: Required for the AI matching functionality

## Project Structure

```
roi-drafter-vercel/
├── api/
│   ├── index.py              # Vercel serverless entry point
│   ├── app.py               # Main Flask application
│   ├── venture_matching/    # Core matching logic
│   └── data/                # Data directory
├── requirements.txt         # Python dependencies
├── vercel.json             # Vercel configuration
├── .vercelignore           # Files to exclude from deployment
└── README.md
```

## Deployment Methods

### Method 1: Deploy via Vercel Dashboard (Recommended for Testing)

1. **Create a New Project**:
   - Go to [vercel.com/dashboard](https://vercel.com/dashboard)
   - Click "Add New Project"
   - Import your Git repository (GitHub, GitLab, or Bitbucket)
   - Or use "Continue with GitHub" to connect your repo

2. **Configure Project**:
   - Framework Preset: **Other**
   - Root Directory: `./` (leave as default)
   - Build Command: (leave empty)
   - Output Directory: (leave empty)

3. **Set Environment Variables**:
   - Go to Project Settings → Environment Variables
   - Add the following required variable:
     - `OPENAI_API_KEY`: Your OpenAI API key
   - Optional variables:
     - `DB_HOST`: Database host (if using database)
     - `DB_NAME`: Database name
     - `DB_PORT`: Database port
     - `DB_USER`: Database user
     - `DB_PASS`: Database password

4. **Deploy**:
   - Click "Deploy"
   - Vercel will automatically detect the `vercel.json` configuration
   - Wait for the deployment to complete (usually 2-3 minutes)

5. **Access Your App**:
   - Once deployed, you'll receive a URL like `https://your-app-name.vercel.app`
   - Visit this URL to access your application

### Method 2: Deploy via Vercel CLI

1. **Install Vercel CLI**:
   ```bash
   npm install -g vercel
   ```

2. **Login to Vercel**:
   ```bash
   vercel login
   ```

3. **Navigate to Project Directory**:
   ```bash
   cd "/mnt/c/Users/psimp/OneDrive - The University of Sydney (Staff)/PVC-Research Enterprise/GenAI-Strategy/roi-drafter-vercel"
   ```

4. **Deploy**:
   ```bash
   vercel
   ```

   Follow the prompts:
   - Set up and deploy? **Y**
   - Which scope? Select your account
   - Link to existing project? **N** (first time)
   - What's your project's name? Enter a name
   - In which directory is your code located? **./`**

5. **Set Environment Variables**:
   ```bash
   vercel env add OPENAI_API_KEY
   ```

   Enter your OpenAI API key when prompted.

6. **Redeploy with Environment Variables**:
   ```bash
   vercel --prod
   ```

## Important Vercel Limitations

### 1. Function Timeout
- **Free Plan**: 10 seconds
- **Hobby Plan**: 10 seconds
- **Pro Plan**: 60 seconds (configurable up to 300 seconds)

The matching process can take several minutes depending on the number of ventures and mentors. **You will need a Pro plan** for this application to work properly due to the AI processing time.

Current configuration in `vercel.json`:
```json
"functions": {
  "api/index.py": {
    "maxDuration": 300,
    "memory": 3008
  }
}
```

### 2. Memory Limits
- **Free/Hobby**: 1024 MB
- **Pro**: Up to 3008 MB (configured in vercel.json)

### 3. File System
- Vercel serverless functions have a **read-only** file system
- Temporary files can be written to `/tmp` (512 MB limit)
- Results are stored temporarily and should be downloaded immediately

### 4. Long-Running Processes
- For very large datasets, consider using Vercel's **Edge Functions** or implementing:
  - Job queuing system
  - Webhook callbacks
  - Progress polling (already implemented)

## Testing Your Deployment

1. **Health Check**:
   ```bash
   curl https://your-app-name.vercel.app/api/health
   ```

2. **Access Web Interface**:
   - Visit `https://your-app-name.vercel.app`
   - You should see the Venture-Mentor Matching interface

3. **Test File Upload**:
   - Upload a small venture profile (JSON or document)
   - Monitor the progress
   - Download results

## Environment Variables Reference

| Variable | Required | Description |
|----------|----------|-------------|
| `OPENAI_API_KEY` | Yes | OpenAI API key for embeddings and AI scoring |
| `FLASK_ENV` | No | Set to `production` (auto-configured) |
| `DB_HOST` | No | Database host (if using database features) |
| `DB_NAME` | No | Database name |
| `DB_PORT` | No | Database port |
| `DB_USER` | No | Database username |
| `DB_PASS` | No | Database password |

## Troubleshooting

### Deployment Fails

1. **Check Logs**:
   ```bash
   vercel logs your-deployment-url
   ```

2. **Common Issues**:
   - Missing `OPENAI_API_KEY`: Add it in Project Settings → Environment Variables
   - Python version mismatch: Vercel uses Python 3.9 by default
   - Dependency conflicts: Check `requirements.txt`

### Function Timeout

If you see timeout errors:
1. Upgrade to Vercel Pro plan
2. Increase `maxDuration` in `vercel.json`
3. Optimize the matching algorithm for smaller batches

### File Upload Issues

- Maximum file size: 10 MB (configurable in app.py)
- Supported formats: JSON, XLSX, XLS, PDF, DOCX, DOC, TXT
- Check file validation errors in browser console

### Memory Issues

If you encounter memory errors:
1. Reduce batch size for processing
2. Process fewer ventures at once
3. Upgrade to higher memory tier

## Differences from AWS Deployment

| Feature | AWS Deployment | Vercel Deployment |
|---------|---------------|-------------------|
| **Hosting** | EC2/ECS/EKS | Serverless Functions |
| **Timeout** | No limit | 300s max (Pro) |
| **File System** | Persistent | Read-only + /tmp |
| **Scaling** | Manual/Auto | Automatic |
| **Cost** | Fixed + usage | Pay per invocation |
| **Database** | RDS/Aurora | External (Vercel Postgres or external) |

## Production Considerations

For production deployment, consider:

1. **Database Integration**:
   - Use Vercel Postgres or external database
   - Store mentor data in database instead of Excel files

2. **File Storage**:
   - Use Vercel Blob Storage for uploads
   - Store results in cloud storage (S3, Vercel Blob)

3. **Authentication**:
   - Implement user authentication
   - Use Vercel Edge Config for API keys

4. **Monitoring**:
   - Enable Vercel Analytics
   - Set up error tracking (Sentry, etc.)

5. **Custom Domain**:
   - Add custom domain in Project Settings
   - Configure DNS records

## Cost Estimates

### Vercel Pricing Tiers

- **Hobby**: Free (10s timeout, limited builds)
- **Pro**: $20/month (300s timeout, unlimited builds)
- **Enterprise**: Custom pricing

### Expected Costs

For testing with ~10-20 ventures/month:
- **Hobby**: Free (but may timeout)
- **Pro**: $20/month (recommended)

## Support

For issues with:
- **Deployment**: Check Vercel documentation or support
- **Application Logic**: Contact development team
- **OpenAI API**: Check OpenAI status and billing

## Next Steps

1. Deploy the application using Method 1 or 2 above
2. Configure environment variables
3. Test with sample data
4. Monitor performance and costs
5. Consider upgrading plan if needed

## Additional Resources

- [Vercel Python Documentation](https://vercel.com/docs/functions/serverless-functions/runtimes/python)
- [Vercel CLI Documentation](https://vercel.com/docs/cli)
- [Flask on Vercel Guide](https://vercel.com/guides/using-flask-with-vercel)
- [OpenAI API Documentation](https://platform.openai.com/docs)

---

**Note**: This is a testing deployment setup. For production use with ICT, follow the AWS deployment guide in `DEPLOYMENT_GUIDE.md`.
