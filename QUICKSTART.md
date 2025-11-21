# Quick Start Guide: Deploy to Vercel in 5 Minutes

This guide will get your Venture-Mentor Matching app deployed to Vercel quickly.

## Prerequisites

- GitHub account
- Vercel account (free sign-up at [vercel.com](https://vercel.com))
- OpenAI API key

## Step 1: Push to GitHub

1. **Initialize Git Repository** (if not already done):
   ```bash
   cd "/mnt/c/Users/psimp/OneDrive - The University of Sydney (Staff)/PVC-Research Enterprise/GenAI-Strategy/roi-drafter-vercel"
   git init
   git add .
   git commit -m "Initial commit - Vercel deployment version"
   ```

2. **Create GitHub Repository**:
   - Go to [github.com/new](https://github.com/new)
   - Name: `roi-drafter-vercel` (or your preferred name)
   - Make it Private (recommended for internal testing)
   - Don't initialize with README (we already have files)
   - Click "Create repository"

3. **Push to GitHub**:
   ```bash
   git remote add origin https://github.com/YOUR_USERNAME/roi-drafter-vercel.git
   git branch -M main
   git push -u origin main
   ```

## Step 2: Deploy to Vercel

### Option A: Via Vercel Dashboard (Easiest)

1. **Go to Vercel Dashboard**:
   - Visit [vercel.com/dashboard](https://vercel.com/dashboard)
   - Click "Add New" → "Project"

2. **Import Repository**:
   - Click "Import Git Repository"
   - If not connected, click "Continue with GitHub"
   - Find and select your `roi-drafter-vercel` repository
   - Click "Import"

3. **Configure Project**:
   - **Project Name**: `roi-drafter-vercel` (or your choice)
   - **Framework Preset**: Other
   - **Root Directory**: `./` (leave as default)
   - **Build Command**: Leave empty
   - **Output Directory**: Leave empty
   - **Install Command**: Leave empty (Vercel auto-detects Python)

4. **Add Environment Variables**:
   - Click "Environment Variables"
   - Add: `OPENAI_API_KEY` = `your-openai-api-key-here`
   - Click "Add" for each variable

5. **Deploy**:
   - Click "Deploy"
   - Wait 2-3 minutes for deployment to complete
   - You'll get a URL like `https://roi-drafter-vercel.vercel.app`

### Option B: Via Vercel CLI (Advanced)

1. **Install Vercel CLI**:
   ```bash
   npm install -g vercel
   ```

2. **Login**:
   ```bash
   vercel login
   ```

3. **Deploy**:
   ```bash
   cd "/mnt/c/Users/psimp/OneDrive - The University of Sydney (Staff)/PVC-Research Enterprise/GenAI-Strategy/roi-drafter-vercel"
   vercel
   ```

4. **Add Environment Variable**:
   ```bash
   vercel env add OPENAI_API_KEY
   ```

   Paste your OpenAI API key when prompted.

5. **Deploy to Production**:
   ```bash
   vercel --prod
   ```

## Step 3: Test Your Deployment

1. **Visit Your URL**:
   - Open the Vercel URL (e.g., `https://roi-drafter-vercel.vercel.app`)
   - You should see the Venture-Mentor Matching interface

2. **Check Health**:
   ```bash
   curl https://your-app.vercel.app/api/health
   ```

3. **Test Upload**:
   - Upload a small venture profile (JSON or document)
   - Monitor progress
   - Download results

## Important Notes

### Function Timeout Warning

- **Free/Hobby Plans**: 10-second timeout (may not be enough for processing)
- **Pro Plan**: Up to 300 seconds (recommended for this app)

If you see timeout errors, you'll need to upgrade to Vercel Pro ($20/month).

### Supported File Formats

- Venture profiles: `.json`, `.pdf`, `.docx`, `.doc`, `.txt`
- Mentor data: Managed in backend (`.xlsx`, `.xls`)

### Maximum File Size

- 10 MB per file (configurable in code)

## Troubleshooting

### Deployment Fails

**Check build logs**:
1. Go to Vercel Dashboard
2. Click on your project
3. Click on the failed deployment
4. View "Building" logs

**Common issues**:
- Missing `OPENAI_API_KEY`: Add it in Project Settings → Environment Variables
- Python dependency issues: Check `requirements.txt`

### Function Timeout

**Solution**: Upgrade to Vercel Pro
1. Go to Vercel Dashboard
2. Click "Upgrade to Pro"
3. Follow payment setup

### App Not Loading

**Check**:
1. Environment variables are set correctly
2. Deployment succeeded (green checkmark)
3. No errors in Function logs
4. Try accessing `/api/health` endpoint

### Can't Upload Files

**Check**:
1. File format is supported
2. File size is under 10 MB
3. Browser console for errors (F12 → Console)

## Next Steps

Once deployed:

1. **Test thoroughly** with sample data
2. **Monitor usage** in Vercel dashboard
3. **Check costs** if on Pro plan
4. **Add custom domain** (optional):
   - Go to Project Settings → Domains
   - Add your domain
   - Configure DNS

5. **Set up monitoring** (optional):
   - Enable Vercel Analytics
   - Set up Sentry for error tracking

## Getting Help

- **Vercel Documentation**: [vercel.com/docs](https://vercel.com/docs)
- **Deployment Issues**: Check `VERCEL_DEPLOYMENT.md`
- **App Issues**: Check logs in Vercel Dashboard
- **OpenAI Issues**: Check [platform.openai.com](https://platform.openai.com)

## Comparison: Vercel vs ICT Deployment

| Feature | Vercel (Testing) | ICT (Production) |
|---------|-----------------|------------------|
| Setup Time | 5 minutes | Days/weeks |
| Cost | $0-20/month | Variable |
| Timeout | 10-300s | No limit |
| Scaling | Automatic | Manual |
| Database | External only | Integrated |
| Best For | Quick testing | Production use |

---

**Ready to deploy?** Follow Step 1 above to get started!
