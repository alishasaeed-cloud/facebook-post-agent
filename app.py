"""
Facebook Post Agent
-------------------
Generates a Facebook post with AI (Groq) and publishes it to your Facebook Page
using the Facebook Graph API.

Secrets required (Streamlit Cloud -> App settings -> Secrets):
    GROQ_API_KEY = "..."
    FB_PAGE_ID = "..."
    FB_PAGE_ACCESS_TOKEN = "..."
"""

import requests
import streamlit as st
from groq import Groq

# ----------------------------------------------------------------------------
# Config
# ----------------------------------------------------------------------------
GRAPH_VERSION = "v21.0"
GRAPH_URL = f"https://graph.facebook.com/{GRAPH_VERSION}"
GROQ_MODEL = "llama-3.3-70b-versatile"

st.set_page_config(page_title="Facebook Post Agent", page_icon="📣", layout="centered")


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
def get_secret(name: str) -> str:
    """Read a secret safely from Streamlit secrets."""
    try:
        return st.secrets[name]
    except Exception:
        return ""


def generate_post(topic: str, tone: str, language: str, length: str,
                  use_emojis: bool, use_hashtags: bool, extra: str) -> str:
    """Generate a Facebook post using the Groq API."""
    api_key = get_secret("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY is missing in Streamlit secrets.")

    client = Groq(api_key=api_key)

    length_guide = {
        "Short": "2-3 sentences",
        "Medium": "a short paragraph of 4-6 sentences",
        "Long": "2-3 short paragraphs",
    }[length]

    prompt = f"""Write a Facebook post.

Topic: {topic}
Tone: {tone}
Language: {language}
Length: {length_guide}
Emojis: {"use a few relevant emojis" if use_emojis else "do not use emojis"}
Hashtags: {"add 3-5 relevant hashtags at the end" if use_hashtags else "do not add hashtags"}
Extra instructions: {extra if extra else "none"}

Rules:
- Start with a strong hook in the first line.
- End with a clear call to action or a question to boost engagement.
- Output ONLY the final post text, nothing else (no quotes, no explanations)."""

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system",
             "content": "You are an expert social media copywriter who writes engaging Facebook posts."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.8,
        max_tokens=700,
    )
    return response.choices[0].message.content.strip()


def post_to_facebook(message: str, image_url: str = "") -> dict:
    """Publish a post (text or text + image) to a Facebook Page."""
    page_id = get_secret("FB_PAGE_ID")
    token = get_secret("FB_PAGE_ACCESS_TOKEN")
    if not page_id or not token:
        raise ValueError("FB_PAGE_ID or FB_PAGE_ACCESS_TOKEN is missing in Streamlit secrets.")

    if image_url:
        endpoint = f"{GRAPH_URL}/{page_id}/photos"
        payload = {"caption": message, "url": image_url, "access_token": token}
    else:
        endpoint = f"{GRAPH_URL}/{page_id}/feed"
        payload = {"message": message, "access_token": token}

    resp = requests.post(endpoint, data=payload, timeout=30)
    data = resp.json()
    if resp.status_code != 200 or "error" in data:
        err = data.get("error", {}).get("message", resp.text)
        raise RuntimeError(f"Facebook API error: {err}")
    return data


# ----------------------------------------------------------------------------
# UI
# ----------------------------------------------------------------------------
st.title("📣 Facebook Post Agent")
st.caption("Generate an AI-written post, review it, then publish it to your Facebook Page.")

if "post_text" not in st.session_state:
    st.session_state.post_text = ""

with st.form("generator"):
    topic = st.text_area("What should the post be about?",
                         placeholder="e.g. Launching our new online course on AI for beginners",
                         height=100)
    col1, col2 = st.columns(2)
    with col1:
        tone = st.selectbox("Tone", ["Professional", "Friendly", "Funny", "Inspirational",
                                     "Urgent / Promotional", "Storytelling"])
        length = st.selectbox("Length", ["Short", "Medium", "Long"], index=1)
    with col2:
        language = st.selectbox("Language", ["English", "Urdu", "Roman Urdu", "Hindi", "Arabic"])
        use_emojis = st.checkbox("Use emojis", value=True)
        use_hashtags = st.checkbox("Add hashtags", value=True)
    extra = st.text_input("Extra instructions (optional)",
                          placeholder="e.g. mention the 20% discount, keep it under 100 words")
    submitted = st.form_submit_button("✨ Generate Post", use_container_width=True)

if submitted:
    if not topic.strip():
        st.warning("Please enter a topic first.")
    else:
        with st.spinner("Writing your post..."):
            try:
                st.session_state.post_text = generate_post(
                    topic, tone, language, length, use_emojis, use_hashtags, extra
                )
            except Exception as e:
                st.error(f"Could not generate the post: {e}")

if st.session_state.post_text:
    st.subheader("Preview & edit")
    st.session_state.post_text = st.text_area(
        "You can edit the post before publishing",
        value=st.session_state.post_text,
        height=250,
    )
    image_url = st.text_input("Image URL (optional, must be a public direct link)")
    if image_url:
        st.image(image_url, use_container_width=True)

    confirm = st.checkbox("I have reviewed this post and want to publish it")
    if st.button("🚀 Post to Facebook", type="primary", use_container_width=True,
                 disabled=not confirm):
        with st.spinner("Publishing..."):
            try:
                result = post_to_facebook(st.session_state.post_text, image_url.strip())
                post_id = result.get("post_id") or result.get("id")
                st.success(f"Posted successfully! Post ID: {post_id}")
                st.balloons()
            except Exception as e:
                st.error(str(e))

with st.expander("ℹ️ Setup help"):
    st.markdown(
        """
- Facebook's API only allows posting to a **Facebook Page** you manage, not a personal profile.
- Required secrets: `GROQ_API_KEY`, `FB_PAGE_ID`, `FB_PAGE_ACCESS_TOKEN`.
- Page token needs the `pages_manage_posts` and `pages_read_engagement` permissions.
"""
    )
