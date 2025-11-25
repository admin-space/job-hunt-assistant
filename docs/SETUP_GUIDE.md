# 🚀 Setup Guide - AI Job Hunt Assistant

## Quick Start (5 Minutes)

### 1. Install Python Dependencies

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install requirements
pip install -r requirements.txt
```

### 2. Get Gemini API Key

1. Visit [Google AI Studio](https://ai.google.dev)
2. Click "Get API Key"
3. Create new project or select existing
4. Copy your API key

### 3. Set Environment Variable

```bash
# Linux/Mac
export GEMINI_API_KEY="your_api_key_here"

# Windows (PowerShell)
$env:GEMINI_API_KEY="your_api_key_here"

# Windows (CMD)
set GEMINI_API_KEY=your_api_key_here
```

### 4. Run the Assistant

```bash
python complete_system.py
```

---

## Detailed Configuration

### Environment Variables

Create a `.env` file in the project root:

```bash
# Required
GEMINI_API_KEY=your_gemini_api_key_here

# Optional
JOB_HUNT_INTERACTIVE=true  # Set to false for automated runs
STORAGE_PATH=./job_hunt_data
LOG_LEVEL=INFO  # DEBUG, INFO, WARNING, ERROR

# Email Configuration (Optional)
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SENDER_EMAIL=your_email@gmail.com
SENDER_PASSWORD=your_app_password
```

### Gmail App Password Setup (For Follow-ups)

If you want real email sending:

1. Enable 2-Factor Authentication on Gmail
2. Go to [App Passwords](https://myaccount.google.com/apppasswords)
3. Create app password for "Mail"
4. Use this password in `.env` file

---

## Testing the Installation

### Run Unit Tests

```bash
# Install test dependencies
pip install pytest pytest-asyncio pytest-cov

# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=. --cov-report=html
```

### Manual Testing

```python
# Test Job Finder
python job_finder_agent.py

# Test Resume Tailor
python resume_tailor_agent.py

# Test Tracker & Follow-up
python tracker_followup_agents.py
```

---

## Customization Guide

### 1. Modify User Profile Template

Edit `complete_system.py`:

```python
user_profile = UserProfile(
    name="Your Name",
    email="your.email@example.com",
    phone="+1-555-0100",
    target_roles=[
        "Your Target Role 1",
        "Your Target Role 2"
    ],
    locations=["Your Location 1", "Your Location 2"],
    experience_years=5,
    skills=["Skill1", "Skill2", "Skill3"],
    # Add more fields as needed
)
```

### 2. Adjust Search Parameters

```python
# In complete_system.py
await assistant.run_full_pipeline(
    max_jobs=50,              # Find more jobs
    min_match_score=0.7,      # Higher threshold
    generate_cover_letters=True
)
```

### 3. Customize Resume Template

Edit `resume_tailor_agent.py`, modify `PDFDocumentGenerator`:

```python
def _setup_custom_styles(self):
    # Change colors
    self.styles.add(ParagraphStyle(
        name='CustomHeading',
        fontSize=18,  # Larger heading
        textColor=colors.HexColor('#0066cc'),  # Blue color
        # ... more customizations
    ))
```

### 4. Change Follow-up Timing

```python
# Follow up after 3 days instead of 7
await assistant.send_followups(days_after_application=3)
```

---

## Troubleshooting

### Issue: "Module not found"

```bash
# Reinstall dependencies
pip install --upgrade -r requirements.txt
```

### Issue: "API Key Invalid"

```bash
# Verify your key is set
echo $GEMINI_API_KEY

# Test API directly
python -c "import google.generativeai as genai; genai.configure(api_key='YOUR_KEY'); print('✓ API key valid')"
```

### Issue: "Permission denied" for PDF generation

```bash
# Create output directory
mkdir -p job_hunt_data/resumes
chmod 755 job_hunt_data/resumes
```

### Issue: Low match scores

The AI matching may be conservative. Try:
- Lower `min_match_score` to 0.4-0.5
- Add more relevant skills to your profile
- Expand target roles list

### Issue: No jobs found

Check:
- Your target roles are common job titles
- Locations include "Remote" for more options
- Try running with higher `max_jobs` parameter

---

## Performance Optimization

### 1. Parallel Processing

Increase concurrent job searches:

```python
# In job_finder_agent.py
search_tasks = []
for role in user_profile.target_roles:
    for location in user_profile.locations[:5]:  # Limit locations
        # ... create tasks
```

### 2. Caching

Add Redis for caching search results:

```bash
pip install redis
```

```python
# Add to job_finder_agent.py
import redis
cache = redis.Redis(host='localhost', port=6379, db=0)
```

### 3. Rate Limiting

Adjust Gemini API calls:

```python
# In resume_tailor_agent.py
generation_config=genai.types.GenerationConfig(
    temperature=0.7,
    max_output_tokens=2048,
    top_p=0.8,  # Add for faster responses
)
```

---

## Deployment Options

### Option 1: Local Automation (Cron/Task Scheduler)

**Linux/Mac (Cron):**

```bash
# Edit crontab
crontab -e

# Run daily at 9 AM
0 9 * * * cd /path/to/job-hunt-assistant && /path/to/venv/bin/python complete_system.py
```

**Windows (Task Scheduler):**

1. Open Task Scheduler
2. Create Basic Task
3. Trigger: Daily at 9:00 AM
4. Action: Start Program
   - Program: `C:\Python310\python.exe`
   - Arguments: `complete_system.py`
   - Start in: `C:\path\to\job-hunt-assistant`

### Option 2: Google Cloud Run

```bash
# Create Dockerfile
cat > Dockerfile << 'EOF'
FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["python", "complete_system.py"]
EOF

# Deploy to Cloud Run
gcloud run deploy job-hunt-assistant \
  --source . \
  --platform managed \
  --region us-central1 \
  --set-env-vars GEMINI_API_KEY=$GEMINI_API_KEY
```

### Option 3: AWS Lambda

```bash
# Package application
pip install -r requirements.txt -t package/
cp *.py package/
cd package && zip -r ../job-hunt-assistant.zip .

# Upload to Lambda (use AWS Console or CLI)
```

---

## Advanced Configuration

### Custom Job Sources

Add your own job board scrapers:

```python
# In job_finder_agent.py
class CustomJobBoardScraper:
    async def search(self, role, location):
        # Your custom scraping logic
        pass

# Register in JobSearchTool
self.custom_scrapers = [CustomJobBoardScraper()]
```

### Resume Templates

Create multiple resume styles:

```python
# In resume_tailor_agent.py
class ResumeTemplateFactory:
    @staticmethod
    def get_template(style="modern"):
        if style == "modern":
            return ModernTemplate()
        elif style == "classic":
            return ClassicTemplate()
        # ... more templates
```

### Notification Channels

Add Slack/Discord notifications:

```bash
pip install slack-sdk discord-webhook
```

```python
from slack_sdk import WebClient

class SlackNotifier:
    def __init__(self, token):
        self.client = WebClient(token=token)
    
    async def send_alert(self, message):
        self.client.chat_postMessage(
            channel="#job-hunt",
            text=message
        )
```

---

## Monitoring & Observability

### View Logs

```bash
# Real-time monitoring
tail -f job_hunt_assistant.log

# Search for errors
grep "ERROR" job_hunt_assistant.log

# View metrics
cat job_hunt_data/traces.json | jq '.[] | select(.duration_ms > 1000)'
```

### Metrics Dashboard

Create a simple dashboard:

```python
# metrics_dashboard.py
import json
from pathlib import Path

traces = json.loads(Path("job_hunt_data/traces.json").read_text())

print("Performance Metrics:")
print(f"  Total Actions: {len(traces)}")
print(f"  Avg Duration: {sum(t['duration_ms'] for t in traces)/len(traces):.2f}ms")
print(f"  Slowest Action: {max(traces, key=lambda x: x['duration_ms'])}")
```

---

## Security Best Practices

### 1. Never Commit Secrets

```bash
# Add to .gitignore
echo ".env" >> .gitignore
echo "job_hunt_data/" >> .gitignore
echo "*.log" >> .gitignore
```

### 2. Use Environment Variables

```python
import os
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")
```

### 3. Secure Storage

```bash
# Encrypt sensitive data
pip install cryptography

# Use in memory_bank.py for encrypted storage
```

---

## Support & Resources

### Getting Help

1. **Check logs**: `job_hunt_assistant.log`
2. **Review traces**: `job_hunt_data/traces.json`
3. **GitHub Issues**: [Report bugs here]
4. **Kaggle Discord**: Ask in course channel

### Additional Resources

- [Google Gemini Docs](https://ai.google.dev/docs)
- [Pydantic Documentation](https://docs.pydantic.dev)
- [AsyncIO Guide](https://docs.python.org/3/library/asyncio.html)
- [ReportLab User Guide](https://www.reportlab.com/docs/)

---

## Upgrade Path

### Stay Updated

```bash
# Pull latest changes
git pull origin main

# Update dependencies
pip install --upgrade -r requirements.txt

# Run database migrations (if any)
python migrate.py
```

### Breaking Changes

Check `CHANGELOG.md` for version-specific updates.

---

**Need help?** Open an issue on GitHub or reach out on Kaggle Discord!