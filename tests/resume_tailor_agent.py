"""
Resume Tailor Agent
Generates customized resumes and cover letters using Gemini.
Implements: Document generation, Prompt engineering, PDF creation
"""

import asyncio
import hashlib
from typing import Dict, Any, Optional
from datetime import datetime
from pathlib import Path
import google.generativeai as genai
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors

from main_orchestrator import (
    BaseAgent, JobPosting, UserProfile, ApplicationRecord,
    JobStatus, ObservabilityManager, MemoryBank
)


class ResumeGenerator:
    """
    Generates ATS-friendly resumes tailored to specific jobs.
    Uses Gemini for intelligent content optimization.
    """
    
    def __init__(self, gemini_api_key: str):
        genai.configure(api_key=gemini_api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash-exp')
    
    async def generate_resume_content(
        self,
        user_profile: UserProfile,
        job_posting: JobPosting
    ) -> Dict[str, Any]:
        """
        Generate tailored resume content using Gemini.
        Optimizes for ATS (Applicant Tracking Systems) and job requirements.
        """
        
        prompt = f"""
You are an expert resume writer. Create a tailored resume for this job application.

USER PROFILE:
Name: {user_profile.name}
Email: {user_profile.email}
Phone: {user_profile.phone}
Experience: {user_profile.experience_years} years
Skills: {', '.join(user_profile.skills)}
Education: {user_profile.education}
Work Experience: {user_profile.work_experience}

JOB POSTING:
Title: {job_posting.title}
Company: {job_posting.company}
Location: {job_posting.location}
Requirements: {', '.join(job_posting.requirements)}
Description: {job_posting.description}

TASK:
1. Create a compelling professional summary (3-4 sentences) tailored to this role
2. Identify the top 8-10 relevant skills from the user's profile
3. Rewrite work experience bullet points to emphasize relevant achievements
4. Ensure ATS optimization by including keywords from job requirements

Return ONLY a JSON object with this structure:
{{
  "summary": "Professional summary here...",
  "skills": ["skill1", "skill2", ...],
  "experience_bullets": [
    {{"role": "title", "company": "name", "bullets": ["achievement 1", "achievement 2"]}},
    ...
  ],
  "keywords": ["keyword1", "keyword2", ...]
}}
"""
        
        try:
            response = await asyncio.to_thread(
                self.model.generate_content,
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.7,
                    max_output_tokens=2048,
                )
            )
            
            content_text = response.text.strip()
            
            # Extract JSON from response (handle markdown code blocks)
            import json
            if "```json" in content_text:
                content_text = content_text.split("```json")[1].split("```")[0]
            elif "```" in content_text:
                content_text = content_text.split("```")[1].split("```")[0]
            
            resume_data = json.loads(content_text)
            return resume_data
            
        except Exception as e:
            print(f"Error generating resume content: {e}")
            # Fallback to basic template
            return self._fallback_resume_content(user_profile, job_posting)
    
    def _fallback_resume_content(
        self,
        user_profile: UserProfile,
        job_posting: JobPosting
    ) -> Dict[str, Any]:
        """Fallback resume generation without AI"""
        return {
            "summary": f"Experienced {job_posting.title} with {user_profile.experience_years} years of expertise in technology.",
            "skills": user_profile.skills[:10],
            "experience_bullets": [
                {
                    "role": exp.get("title", ""),
                    "company": exp.get("company", ""),
                    "bullets": exp.get("responsibilities", [])[:3]
                }
                for exp in user_profile.work_experience
            ],
            "keywords": job_posting.requirements[:5]
        }


class CoverLetterGenerator:
    """Generates personalized cover letters using Gemini"""
    
    def __init__(self, gemini_api_key: str):
        genai.configure(api_key=gemini_api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash-exp')
    
    async def generate_cover_letter(
        self,
        user_profile: UserProfile,
        job_posting: JobPosting
    ) -> str:
        """Generate compelling cover letter"""
        
        prompt = f"""
Write a professional cover letter for this job application.

USER PROFILE:
Name: {user_profile.name}
Experience: {user_profile.experience_years} years
Skills: {', '.join(user_profile.skills[:5])}
Recent Role: {user_profile.work_experience[0] if user_profile.work_experience else 'N/A'}

JOB:
Title: {job_posting.title}
Company: {job_posting.company}
Requirements: {', '.join(job_posting.requirements[:3])}

REQUIREMENTS:
- Professional tone
- 3-4 paragraphs maximum
- Highlight relevant experience
- Show enthusiasm for the role
- Include specific examples

Return ONLY the cover letter text, no JSON or extra formatting.
"""
        
        try:
            response = await asyncio.to_thread(
                self.model.generate_content,
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.8,
                    max_output_tokens=1024,
                )
            )
            
            return response.text.strip()
            
        except Exception as e:
            print(f"Error generating cover letter: {e}")
            return self._fallback_cover_letter(user_profile, job_posting)
    
    def _fallback_cover_letter(
        self,
        user_profile: UserProfile,
        job_posting: JobPosting
    ) -> str:
        """Fallback cover letter template"""
        return f"""Dear Hiring Manager,

I am writing to express my strong interest in the {job_posting.title} position at {job_posting.company}. With {user_profile.experience_years} years of experience in the field, I am confident in my ability to contribute to your team.

My background in {', '.join(user_profile.skills[:3])} aligns well with the requirements for this role. I am particularly excited about the opportunity to work at {job_posting.company} because of your innovative approach to technology.

I would welcome the opportunity to discuss how my experience and skills can benefit your team. Thank you for considering my application.

Sincerely,
{user_profile.name}
"""


class PDFDocumentGenerator:
    """
    Generates professional PDF documents.
    Implements course requirement: Custom tools (document generation)
    """
    
    def __init__(self, output_dir: Path = Path("./resumes")):
        self.output_dir = output_dir
        self.output_dir.mkdir(exist_ok=True)
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()
    
    def _setup_custom_styles(self):
        """Setup custom PDF styles"""
        self.styles.add(ParagraphStyle(
            name='CustomHeading',
            parent=self.styles['Heading1'],
            fontSize=16,
            textColor=colors.HexColor('#1a1a1a'),
            spaceAfter=12,
            spaceBefore=12
        ))
        
        self.styles.add(ParagraphStyle(
            name='SectionHeading',
            parent=self.styles['Heading2'],
            fontSize=12,
            textColor=colors.HexColor('#2c3e50'),
            spaceAfter=6,
            spaceBefore=10
        ))
    
    async def create_resume_pdf(
        self,
        user_profile: UserProfile,
        resume_content: Dict[str, Any],
        job_posting: JobPosting
    ) -> str:
        """Generate PDF resume"""
        
        filename = f"resume_{job_posting.company}_{job_posting.job_id}.pdf"
        filepath = self.output_dir / filename
        
        # Create PDF document
        doc = SimpleDocTemplate(
            str(filepath),
            pagesize=letter,
            rightMargin=0.75*inch,
            leftMargin=0.75*inch,
            topMargin=0.75*inch,
            bottomMargin=0.75*inch
        )
        
        story = []
        
        # Header: Name and Contact
        header_style = self.styles['CustomHeading']
        story.append(Paragraph(user_profile.name, header_style))
        
        contact_info = f"{user_profile.email} | {user_profile.phone} | {', '.join(user_profile.locations)}"
        story.append(Paragraph(contact_info, self.styles['Normal']))
        story.append(Spacer(1, 0.2*inch))
        
        # Professional Summary
        story.append(Paragraph("PROFESSIONAL SUMMARY", self.styles['SectionHeading']))
        story.append(Paragraph(resume_content['summary'], self.styles['Normal']))
        story.append(Spacer(1, 0.15*inch))
        
        # Skills
        story.append(Paragraph("SKILLS", self.styles['SectionHeading']))
        skills_text = " • ".join(resume_content['skills'])
        story.append(Paragraph(skills_text, self.styles['Normal']))
        story.append(Spacer(1, 0.15*inch))
        
        # Work Experience
        story.append(Paragraph("WORK EXPERIENCE", self.styles['SectionHeading']))
        
        for exp in resume_content['experience_bullets']:
            # Role and company
            role_text = f"<b>{exp['role']}</b> - {exp['company']}"
            story.append(Paragraph(role_text, self.styles['Normal']))
            
            # Bullets
            for bullet in exp['bullets']:
                bullet_text = f"• {bullet}"
                story.append(Paragraph(bullet_text, self.styles['Normal']))
            
            story.append(Spacer(1, 0.1*inch))
        
        # Education
        if user_profile.education:
            story.append(Paragraph("EDUCATION", self.styles['SectionHeading']))
            for edu in user_profile.education:
                edu_text = f"{edu['degree']} - {edu['institution']} ({edu['year']})"
                story.append(Paragraph(edu_text, self.styles['Normal']))
        
        # Build PDF
        doc.build(story)
        
        return str(filepath)
    
    async def create_cover_letter_pdf(
        self,
        user_profile: UserProfile,
        cover_letter_text: str,
        job_posting: JobPosting
    ) -> str:
        """Generate PDF cover letter"""
        
        filename = f"cover_letter_{job_posting.company}_{job_posting.job_id}.pdf"
        filepath = self.output_dir / filename
        
        doc = SimpleDocTemplate(
            str(filepath),
            pagesize=letter,
            rightMargin=1*inch,
            leftMargin=1*inch,
            topMargin=1*inch,
            bottomMargin=1*inch
        )
        
        story = []
        
        # Date
        story.append(Paragraph(datetime.now().strftime("%B %d, %Y"), self.styles['Normal']))
        story.append(Spacer(1, 0.2*inch))
        
        # Company address
        story.append(Paragraph(f"{job_posting.company}", self.styles['Normal']))
        story.append(Paragraph(f"{job_posting.location}", self.styles['Normal']))
        story.append(Spacer(1, 0.2*inch))
        
        # Cover letter body
        for paragraph in cover_letter_text.split('\n\n'):
            if paragraph.strip():
                story.append(Paragraph(paragraph, self.styles['Normal']))
                story.append(Spacer(1, 0.15*inch))
        
        doc.build(story)
        
        return str(filepath)


class ResumeTailorAgent(BaseAgent):
    """
    Main agent for tailoring resumes and cover letters.
    Implements: Sequential workflow, Document generation, Gemini integration
    """
    
    def __init__(
        self,
        observability: ObservabilityManager,
        memory: MemoryBank,
        gemini_api_key: str
    ):
        super().__init__(
            name="ResumeTailorAgent",
            observability=observability,
            memory=memory
        )
        
        self.resume_generator = ResumeGenerator(gemini_api_key)
        self.cover_letter_generator = CoverLetterGenerator(gemini_api_key)
        self.pdf_generator = PDFDocumentGenerator()
    
    async def execute(
        self,
        job_postings: list[JobPosting],
        generate_cover_letter: bool = True
    ) -> list[ApplicationRecord]:
        """
        Generate tailored application materials for job postings.
        
        Args:
            job_postings: List of jobs to generate materials for
            generate_cover_letter: Whether to generate cover letters
            
        Returns:
            List of ApplicationRecord objects with file paths
        """
        start_time = datetime.now()
        
        try:
            user_profile = await self.memory.retrieve_user_profile()
            if not user_profile:
                raise ValueError("User profile not found")
            
            self.logger.info(f"Tailoring resumes for {len(job_postings)} jobs")
            
            applications = []
            
            for job in job_postings:
                try:
                    app = await self._process_single_job(
                        user_profile=user_profile,
                        job_posting=job,
                        generate_cover_letter=generate_cover_letter
                    )
                    applications.append(app)
                    
                except Exception as e:
                    self.logger.error(f"Error processing job {job.job_id}: {e}")
                    continue
            
            # Log execution
            duration_ms = (datetime.now() - start_time).total_seconds() * 1000
            await self._trace_execution(
                action="tailor_resumes",
                input_data={"job_count": len(job_postings)},
                output_data={"applications_created": len(applications)},
                duration_ms=duration_ms
            )
            
            self.logger.info(f"Created {len(applications)} application packages")
            return applications
            
        except Exception as e:
            self.logger.error(f"Error in resume tailoring: {e}", exc_info=True)
            self.observability.increment_metric("errors")
            raise
    
    async def _process_single_job(
        self,
        user_profile: UserProfile,
        job_posting: JobPosting,
        generate_cover_letter: bool
    ) -> ApplicationRecord:
        """Process single job: generate resume and cover letter"""
        
        self.logger.info(f"Processing: {job_posting.title} at {job_posting.company}")
        
        # Generate resume content
        resume_content = await self.resume_generator.generate_resume_content(
            user_profile=user_profile,
            job_posting=job_posting
        )
        
        # Create resume PDF
        resume_path = await self.pdf_generator.create_resume_pdf(
            user_profile=user_profile,
            resume_content=resume_content,
            job_posting=job_posting
        )
        
        cover_letter_path = None
        if generate_cover_letter:
            # Generate cover letter
            cover_letter_text = await self.cover_letter_generator.generate_cover_letter(
                user_profile=user_profile,
                job_posting=job_posting
            )
            
            # Create cover letter PDF
            cover_letter_path = await self.pdf_generator.create_cover_letter_pdf(
                user_profile=user_profile,
                cover_letter_text=cover_letter_text,
                job_posting=job_posting
            )
        
        # Create application record
        app_id = f"app_{hashlib.md5(f'{job_posting.job_id}{datetime.now()}'.encode()).hexdigest()[:12]}"
        
        application = ApplicationRecord(
            id=app_id,
            job_posting=job_posting,
            status=JobStatus.RESUME_TAILORED,
            tailored_resume_path=resume_path,
            cover_letter_path=cover_letter_path,
            notes=f"Resume and cover letter generated for {job_posting.company}"
        )
        
        self.logger.info(f"✓ Created application package: {app_id}")
        
        return application


# ============================================================================
# TESTING
# ============================================================================

async def test_resume_tailor():
    """Test the ResumeTailorAgent"""
    from main_orchestrator import UserProfile, ObservabilityManager, MemoryBank
    from job_finder_agent import JobFinderAgent
    
    # Setup
    observability = ObservabilityManager()
    memory = MemoryBank()
    
    user_profile = UserProfile(
        name="Jane Smith",
        email="jane.smith@example.com",
        phone="+1-555-0200",
        target_roles=["Software Engineer"],
        locations=["Remote"],
        experience_years=5,
        skills=["Python", "JavaScript", "AWS", "Docker"],
        education=[{"degree": "BS CS", "institution": "Tech University", "year": "2018"}],
        work_experience=[
            {
                "title": "Senior Software Engineer",
                "company": "TechCorp",
                "duration": "2020-2024",
                "responsibilities": [
                    "Led microservices development",
                    "Improved system performance by 40%",
                    "Mentored 3 junior engineers"
                ]
            }
        ]
    )
    
    await memory.store_user_profile(user_profile)
    
    # Get sample jobs
    job_finder = JobFinderAgent(
        observability=observability,
        memory=memory,
        gemini_api_key="your api key"
    )
    
    jobs = await job_finder.execute(max_jobs=2)
    
    # Initialize resume agent
    agent = ResumeTailorAgent(
        observability=observability,
        memory=memory,
        gemini_api_key="your api key"
    )
    
    # Execute
    applications = await agent.execute(job_postings=jobs, generate_cover_letter=True)
    
    # Display results
    print(f"\n{'='*60}")
    print(f"RESUME TAILOR AGENT - TEST RESULTS")
    print(f"{'='*60}")
    
    for app in applications:
        print(f"\nApplication ID: {app.id}")
        print(f"Job: {app.job_posting.title} at {app.job_posting.company}")
        print(f"Resume: {app.tailored_resume_path}")
        print(f"Cover Letter: {app.cover_letter_path}")
        print(f"Status: {app.status}")
    
    print(f"\n{'='*60}\n")


if __name__ == "__main__":
    asyncio.run(test_resume_tailor())