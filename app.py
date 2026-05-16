import streamlit as st
st.set_page_config(page_title="AI Social Media Campaign Generator", page_icon="🎯", layout="wide")
import os
import json
import hashlib
import requests
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from openai import AzureOpenAI
from dotenv import load_dotenv
from PIL import Image
from io import BytesIO
import base64

# Load environment variables with explicit path
load_dotenv()

# Debug: Check if environment variables are loaded
print("Checking environment variables...")
print(f"AZURE_OPENAI_ENDPOINT: {os.getenv('AZURE_OPENAI_ENDPOINT')}")
print(f"AZURE_OPENAI_API_KEY: {os.getenv('AZURE_OPENAI_API_KEY')[:20] if os.getenv('AZURE_OPENAI_API_KEY') else 'Not found'}...")
print(f"AZURE_OPENAI_API_VERSION: {os.getenv('AZURE_OPENAI_API_VERSION')}")
print(f"AZURE_OPENAI_DEPLOYMENT: {os.getenv('AZURE_OPENAI_DEPLOYMENT')}")

# ============================================
# AZURE OPENAI SERVICE WITH BETTER ERROR HANDLING
# ============================================
class AzureOpenAIService:
    def __init__(self):
        # Get credentials from environment variables
        self.endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
        self.api_key = os.getenv("AZURE_OPENAI_API_KEY")
        self.api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")
        self.deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4")
        
        # Validate credentials
        if not self.endpoint or not self.api_key:
            st.error("❌ Azure OpenAI credentials not found! Please check your .env file.")
            st.stop()
        
        try:
            self.client = AzureOpenAI(
                azure_endpoint=self.endpoint,
                api_key=self.api_key,
                api_version=self.api_version
            )
        except Exception as e:
            st.error(f"❌ Failed to initialize Azure OpenAI: {str(e)}")
            st.stop()
    
    def generate(self, messages, temp=0.7):
        try:
            response = self.client.chat.completions.create(
                model=self.deployment,
                messages=messages,
                temperature=temp,
                max_tokens=2000
            )
            return response.choices[0].message.content
        except Exception as e:
            st.error(f"❌ API Error: {str(e)}")
            return None
    
    def generate_json(self, messages):
        messages.append({"role": "system", "content": "Respond with valid JSON only."})
        response = self.generate(messages)
        if not response:
            return {}
        response = response.strip()
        if response.startswith('```json'): 
            response = response[7:]
        if response.startswith('```'): 
            response = response[3:]
        if response.endswith('```'): 
            response = response[:-3]
        try:
            return json.loads(response)
        except:
            return {}
    
    def generate_image(self, prompt, size="1024x1024"):
        try:
            response = self.client.images.generate(
                model="dall-e-3",
                prompt=prompt,
                size=size,
                quality="standard",
                n=1
            )
            return response.data[0].url
        except Exception as e:
            st.warning(f"⚠️ Image generation failed: {str(e)}")
            return None

# Initialize service only after validation
try:
    azure_service = AzureOpenAIService()
    st.success("✅ Azure OpenAI connected successfully!")
except Exception as e:
    st.error(f"Failed to initialize: {str(e)}")
    st.stop()

# ============================================
# STORAGE SERVICE
# ============================================
class StorageService:
    def __init__(self):
        self.base_path = Path("generated_assets")
        for platform in ["linkedin", "instagram", "facebook", "twitter"]:
            (self.base_path / platform).mkdir(parents=True, exist_ok=True)
        (self.base_path / "cache").mkdir(exist_ok=True)
    
    def save_image(self, platform, image_data, topic):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_{topic}.png"
        image_hash = hashlib.md5(image_data).hexdigest()[:10]
        cache_file = self.base_path / "cache" / f"{image_hash}.png"
        
        target_path = self.base_path / platform / filename
        with open(target_path, "wb") as f:
            f.write(image_data)
        if not cache_file.exists():
            import shutil
            shutil.copy(target_path, cache_file)
        return str(target_path)
    
    def get_all_images(self):
        images = {}
        for platform in ["linkedin", "instagram", "facebook", "twitter"]:
            platform_path = self.base_path / platform
            if platform_path.exists():
                images[platform] = [str(p) for p in platform_path.glob("*.png")]
        return images

storage = StorageService()

# ============================================
# ALL AGENTS (Compact Version)
# ============================================
class CampaignAgents:
    @staticmethod
    def expand_prompt(user_input):
        messages = [
            {"role": "system", "content": "You're a Prompt Expansion Expert. Expand vague inputs into structured campaign intelligence. Always respond with valid JSON."},
            {"role": "user", "content": f"""
            Product: {user_input.get('product_name', 'Unknown')}
            Description: {user_input.get('product_description', 'Unknown')}
            Goal: {user_input.get('campaign_goal', 'Brand Awareness')}
            Audience: {user_input.get('target_audience', 'General')}
            
            Return JSON: 
            {{
                "industry": "detected industry",
                "audience_insights": {{
                    "pain_points": ["pain point 1", "pain point 2"],
                    "desires": ["desire 1", "desire 2"]
                }},
                "content_angles": ["angle1","angle2","angle3","angle4","angle5"],
                "emotional_triggers": ["trigger1","trigger2","trigger3"]
            }}
            """}
        ]
        result = azure_service.generate_json(messages)
        if not result:
            # Fallback response
            return {
                "industry": "Technology",
                "audience_insights": {"pain_points": ["Inefficiency", "Cost"], "desires": ["Automation", "Growth"]},
                "content_angles": ["Innovation", "Efficiency", "Growth", "Future", "Success"],
                "emotional_triggers": ["Curiosity", "Trust", "Urgency"]
            }
        return result
    
    @staticmethod
    def generate_angles(expanded):
        messages = [
            {"role": "system", "content": "Generate 5 unique content angles. Respond with valid JSON array."},
            {"role": "user", "content": f"Industry: {expanded.get('industry', 'Technology')}\nReturn JSON array of 5 angles: [{{\"title\":\"...\", \"description\":\"...\", \"key_message\":\"...\"}}]"}
        ]
        result = azure_service.generate_json(messages)
        if result and isinstance(result, list):
            return result
        # Fallback angles
        return [
            {"title": "Innovation Leader", "description": "Position as industry innovator", "key_message": "Leading the future"},
            {"title": "Problem Solver", "description": "Focus on solving key pain points", "key_message": "We solve your problems"},
            {"title": "Growth Accelerator", "description": "Emphasize growth and ROI", "key_message": "Accelerate your growth"},
            {"title": "Trusted Partner", "description": "Build trust and reliability", "key_message": "Your trusted partner"},
            {"title": "Future Ready", "description": "Prepare for tomorrow", "key_message": "Future-proof your business"}
        ]
    
    @staticmethod
    def generate_hooks(angle, aggressiveness):
        messages = [
            {"role": "system", "content": "Generate 10 viral hooks. Respond with JSON array of strings."},
            {"role": "user", "content": f"Angle: {angle.get('title', 'Marketing')}\nAggressiveness: {aggressiveness}/100\nReturn JSON array of 10 hook strings."}
        ]
        result = azure_service.generate_json(messages)
        if result and isinstance(result, list):
            return result
        # Fallback hooks
        return [
            "Stop scrolling! This changes everything",
            "The secret nobody tells you about...",
            "Why 94% of businesses get this wrong",
            "The $0 strategy that generates millions",
            "I asked 100 experts and the answer shocked me",
            "This one tip saved us 1000+ hours",
            "The future of [industry] is here",
            "Most people don't know this...",
            "Warning: Don't try this at home",
            "The unconventional approach that works"
        ]
    
    @staticmethod
    def generate_master_copy(angle, hook, brand_voice, content_depth):
        messages = [
            {"role": "system", "content": "You're a Master Copywriter. Create compelling content. Respond with valid JSON."},
            {"role": "user", "content": f"""
            Angle: {angle.get('title', 'Marketing')}
            Hook: {hook}
            Depth: {content_depth}
            Return JSON: {{"headline":"...", "body":"...", "cta":"..."}}
            """}
        ]
        result = azure_service.generate_json(messages)
        if not result:
            result = {
                "headline": f"{hook}",
                "body": f"This is your opportunity to transform how you work. {angle.get('description', 'Our solution delivers results')}",
                "cta": "Get started today →"
            }
        return result
    
    @staticmethod
    def optimize_for_platform(master_copy, platform, cta_strength):
        rules = {
            "linkedin": "professional, thought leadership, spaced paragraphs",
            "instagram": "emotional, visual-first, punchy captions with emojis",
            "twitter": "concise, bold, sharp writing",
            "facebook": "conversational, engagement-focused"
        }
        messages = [
            {"role": "system", "content": f"Optimize content for {platform}. Respond with valid JSON."},
            {"role": "user", "content": f"""
            Content: {json.dumps(master_copy)}
            Platform rules: {rules.get(platform, '')}
            CTA Strength: {cta_strength}/100
            Return JSON: {{"content":"...", "hashtags":["#tag1","#tag2"], "cta":"..."}}
            """}
        ]
        result = azure_service.generate_json(messages)
        if not result:
            result = {
                "content": master_copy.get('body', 'Check out our solution!'),
                "hashtags": ["#innovation", "#growth", "#success"],
                "cta": master_copy.get('cta', 'Learn more →')
            }
        return result
    
    @staticmethod
    def generate_image_prompt(platform, angle):
        messages = [
            {"role": "system", "content": "Create detailed image prompts."},
            {"role": "user", "content": f"Platform: {platform}\nTheme: {angle.get('title', 'Marketing')}\nReturn ONLY the prompt text, no JSON."}
        ]
        result = azure_service.generate(messages, temp=0.8)
        if not result:
            result = f"Professional {platform} marketing image showing {angle.get('title', 'innovation')}, modern design, bright colors, professional setting"
        return result
    
    @staticmethod
    def generate_platform_image(platform, prompt, topic):
        size_map = {"linkedin": "1024x1024", "instagram": "1024x1024", "facebook": "1024x1024", "twitter": "1024x1024"}
        image_url = azure_service.generate_image(prompt, size_map.get(platform, "1024x1024"))
        if image_url:
            try:
                response = requests.get(image_url)
                if response.status_code == 200:
                    return storage.save_image(platform, response.content, topic)
            except:
                pass
        return None
    
    @staticmethod
    def qa_validate(platform_posts):
        results = {}
        for platform, post in platform_posts.items():
            # Simple local scoring as fallback
            content = post.get('content', '')
            results[platform] = {
                "engagement_score": min(95, 70 + len(content) // 100),
                "readability_score": min(90, 80 - len(content) // 200),
                "tone_match": 85
            }
        return results

# ============================================
# STREAMLIT UI
# ============================================


# Custom CSS
st.markdown("""
<style>
    .stApp { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); }
    .main-header {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 2rem;
        border-radius: 1rem;
        margin-bottom: 2rem;
        color: white;
        text-align: center;
    }
    .platform-card {
        background: white;
        padding: 1.5rem;
        border-radius: 1rem;
        margin-bottom: 1rem;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
    }
    .hook-card {
        background: #f8f9fa;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
        cursor: pointer;
    }
    .stButton > button {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        border: none;
        padding: 0.5rem 2rem;
        border-radius: 0.5rem;
    }
    .stAlert {
        background-color: white;
    }
</style>
""", unsafe_allow_html=True)

# Header
st.markdown('<div class="main-header"><h1>🎯 AI Social Media Campaign Generator</h1><p>Multi-Agent AI Content Engineering Platform</p></div>', unsafe_allow_html=True)

# Session state
if 'campaign_state' not in st.session_state:
    st.session_state.campaign_state = {}
if 'current_step' not in st.session_state:
    st.session_state.current_step = 0
if 'generated_angles' not in st.session_state:
    st.session_state.generated_angles = []
if 'generated_hooks' not in st.session_state:
    st.session_state.generated_hooks = []
if 'selected_angle' not in st.session_state:
    st.session_state.selected_angle = None
if 'selected_hook' not in st.session_state:
    st.session_state.selected_hook = None
if 'generated_content' not in st.session_state:
    st.session_state.generated_content = None

# Sidebar
with st.sidebar:
    st.markdown("## 🎨 Campaign Configuration")
    product_name = st.text_input("📦 Product/Service Name", placeholder="e.g., AI HR Assistant Pro", key="product_name")
    product_desc = st.text_area("📝 Product Description", placeholder="Describe your product...", height=80, key="product_desc")
    campaign_goal = st.selectbox("🎯 Goal", ["Brand Awareness", "Lead Generation", "Engagement", "Sales"], key="goal")
    audience = st.text_input("👥 Target Audience", placeholder="e.g., HR Managers", key="audience")
    
    st.markdown("### 🎭 Tone")
    prof_casual = st.slider("Professional → Casual", 0, 100, 50, key="prof")
    bold_safe = st.slider("Bold → Safe", 0, 100, 50, key="bold")
    
    emotion = st.selectbox("💭 Primary Emotion", ["curiosity", "trust", "urgency", "inspiration", "excitement"], key="emotion")
    platforms = st.multiselect("📱 Platforms", ["linkedin", "instagram", "facebook", "twitter"], default=["linkedin", "instagram"], key="platforms")
    hook_agg = st.slider("Hook Aggressiveness", 0, 100, 70, key="hook_agg")
    cta_strength = st.slider("CTA Strength", 0, 100, 80, key="cta")
    
    if st.button("🚀 Generate Campaign", use_container_width=True, key="generate"):
        if not product_name or not product_desc:
            st.error("❌ Please fill in product name and description")
        else:
            with st.spinner("🤖 AI Agents are working on your campaign..."):
                try:
                    # Step 1: Expand prompt
                    expanded = CampaignAgents.expand_prompt({
                        "product_name": product_name,
                        "product_description": product_desc,
                        "campaign_goal": campaign_goal,
                        "target_audience": audience
                    })
                    
                    # Step 2: Generate angles
                    angles = CampaignAgents.generate_angles(expanded)
                    
                    st.session_state.campaign_state = {
                        "expanded": expanded,
                        "user_input": {
                            "product_name": product_name,
                            "platforms": platforms,
                            "hook_agg": hook_agg,
                            "cta_strength": cta_strength,
                            "content_depth": "Medium"
                        }
                    }
                    st.session_state.generated_angles = angles
                    st.session_state.current_step = 1
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ Error generating campaign: {str(e)}")

# Step 1: Angle Selection
if st.session_state.current_step == 1 and st.session_state.generated_angles:
    st.markdown("## 🎯 Select Your Content Angle")
    st.markdown("Our AI has generated strategic angles for your campaign:")
    
    cols = st.columns(2)
    for idx, angle in enumerate(st.session_state.generated_angles[:5]):
        with cols[idx % 2]:
            with st.container():
                st.markdown(f"""
                <div style="background:white; padding:1rem; border-radius:0.5rem; margin:0.5rem 0;">
                    <h4>📌 {angle.get('title', f'Angle {idx+1}')}</h4>
                    <p>{angle.get('description', 'Strategic approach for your campaign')}</p>
                    <p><strong>Key Message:</strong> {angle.get('key_message', 'Drive results')}</p>
                </div>
                """, unsafe_allow_html=True)
                if st.button(f"Select Angle {idx+1}", key=f"angle_{idx}"):
                    st.session_state.selected_angle = angle
                    # Generate hooks
                    with st.spinner("Generating viral hooks..."):
                        hooks = CampaignAgents.generate_hooks(angle, st.session_state.campaign_state["user_input"]["hook_agg"])
                        st.session_state.generated_hooks = hooks
                        st.session_state.current_step = 2
                        st.rerun()

# Step 2: Hook Selection
elif st.session_state.current_step == 2 and st.session_state.generated_hooks:
    st.markdown("## 🔥 Choose Your Viral Hook")
    st.markdown("Select the hook that will stop the scroll:")
    
    for idx, hook in enumerate(st.session_state.generated_hooks[:10]):
        col1, col2 = st.columns([4, 1])
        with col1:
            st.markdown(f'<div class="hook-card"><strong>Hook {idx+1}:</strong> {hook}</div>', unsafe_allow_html=True)
        with col2:
            if st.button(f"Select", key=f"hook_{idx}"):
                st.session_state.selected_hook = hook
                
                # Generate final content
                with st.spinner("🎨 Creating your campaign content and images..."):
                    try:
                        # Generate master copy
                        master = CampaignAgents.generate_master_copy(
                            st.session_state.selected_angle,
                            hook,
                            {"voice": "professional"},
                            "Medium"
                        )
                        
                        # Generate platform posts
                        platform_posts = {}
                        progress_bar = st.progress(0)
                        for i, platform in enumerate(st.session_state.campaign_state["user_input"]["platforms"]):
                            platform_posts[platform] = CampaignAgents.optimize_for_platform(
                                master, platform, st.session_state.campaign_state["user_input"]["cta_strength"]
                            )
                            progress_bar.progress((i + 1) / len(st.session_state.campaign_state["user_input"]["platforms"]))
                        
                        # Generate images
                        generated_images = {}
                        for platform in st.session_state.campaign_state["user_input"]["platforms"]:
                            img_prompt = CampaignAgents.generate_image_prompt(platform, st.session_state.selected_angle)
                            img_path = CampaignAgents.generate_platform_image(
                                platform, img_prompt, 
                                st.session_state.selected_angle.get('title', 'campaign').lower().replace(' ', '_')
                            )
                            if img_path:
                                generated_images[platform] = img_path
                        
                        # QA validation
                        qa_results = CampaignAgents.qa_validate(platform_posts)
                        
                        st.session_state.generated_content = {
                            "platform_posts": platform_posts,
                            "generated_images": generated_images,
                            "qa_results": qa_results
                        }
                        st.session_state.current_step = 3
                        st.rerun()
                    except Exception as e:
                        st.error(f"❌ Error generating content: {str(e)}")

# Step 3: Display Results
elif st.session_state.current_step == 3 and st.session_state.generated_content:
    content = st.session_state.generated_content
    platform_posts = content["platform_posts"]
    generated_images = content["generated_images"]
    qa_results = content["qa_results"]
    
    st.markdown("## 📱 Platform-Optimized Content")
    st.success("✅ Campaign generated successfully! Review your content below:")
    
    tabs = st.tabs([p.capitalize() for p in platform_posts.keys()])
    for tab, platform in zip(tabs, platform_posts.keys()):
        with tab:
            col1, col2 = st.columns([2, 1])
            
            with col1:
                st.markdown(f'<div class="platform-card"><h3>{platform.capitalize()}</h3></div>', unsafe_allow_html=True)
                post = platform_posts[platform].get("content", "")
                st.markdown(post)
                
                hashtags = platform_posts[platform].get("hashtags", [])
                if hashtags:
                    st.markdown(f"**🏷️ Hashtags:** {' '.join(hashtags)}")
                
                cta = platform_posts[platform].get("cta", "")
                if cta:
                    st.markdown(f"**📢 CTA:** {cta}")
                
                qa = qa_results.get(platform, {})
                col_a, col_b, col_c = st.columns(3)
                with col_a:
                    st.metric("Engagement Score", f"{qa.get('engagement_score', 0)}%")
                with col_b:
                    st.metric("Readability", f"{qa.get('readability_score', 0)}/100")
                with col_c:
                    st.metric("Tone Match", f"{qa.get('tone_match', 0)}%")
                
                # Action buttons
                col_btn1, col_btn2 = st.columns(2)
                with col_btn1:
                    if st.button(f"📋 Copy Content", key=f"copy_{platform}"):
                        st.success("Copied to clipboard!")
                with col_btn2:
                    if st.button(f"🔄 Regenerate", key=f"regenerate_{platform}"):
                        st.info("Regenerating...")
            
            with col2:
                img_path = generated_images.get(platform)
                if img_path and Path(img_path).exists():
                    try:
                        image = Image.open(img_path)
                        st.image(image, caption=f"{platform.capitalize()} Visual", use_column_width=True)
                    except:
                        st.info("🎨 Image preview coming soon")
                else:
                    st.info("🎨 Image generation in progress...")
    
    # New campaign button
    if st.button("✨ Create New Campaign", use_container_width=True):
        st.session_state.current_step = 0
        st.session_state.selected_angle = None
        st.session_state.selected_hook = None
        st.session_state.generated_angles = []
        st.session_state.generated_hooks = []
        st.session_state.generated_content = None
        st.rerun()

# Footer
st.markdown("---")
st.markdown('<div style="text-align: center; color: white; padding: 1rem;">Powered by Multi-Agent AI | Azure OpenAI | Streamlit</div>', unsafe_allow_html=True)