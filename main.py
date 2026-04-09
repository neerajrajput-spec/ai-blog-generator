import streamlit as st
from typing import TypedDict, List
from langgraph.graph import StateGraph
from groq import Groq
import os
from dotenv import load_dotenv
from fpdf import FPDF
import urllib.parse
import requests
from PIL import Image
from io import BytesIO

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# ---------------- STATE ----------------
class BlogState(TypedDict):
    topic: str
    plan: str
    blog: str
    images: List[str]

# ---------------- LLM ----------------
def ask_llm(prompt):
    res = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[{"role": "user", "content": prompt}]
    )
    return res.choices[0].message.content

# ---------------- NODES ----------------
def orchestrator(state):
    topic = state["topic"]

    plan = ask_llm(f"""
    Create a blog outline for: {topic}

    Include:
    - Title
    - Introduction
    - Key Points
    - Future Scope
    - Conclusion
    """)

    return {"plan": plan}


def worker(state):
    blog = ask_llm(f"""
    Write a detailed and engaging blog using this plan:

    {state['plan']}
    """)

    return {"blog": blog}


def image_node(state):
    topic = state["topic"]

    images = []
    for i in range(3):
        prompt = urllib.parse.quote(f"{topic} realistic {i}")
        url = f"https://image.pollinations.ai/prompt/{prompt}?nologo=true"
        images.append(url)

    return {"images": images}

# ---------------- GRAPH ----------------
def build_graph():
    builder = StateGraph(BlogState)

    builder.add_node("orchestrator", orchestrator)
    builder.add_node("worker", worker)
    builder.add_node("image", image_node)

    builder.set_entry_point("orchestrator")
    builder.add_edge("orchestrator", "worker")
    builder.add_edge("worker", "image")

    return builder.compile()


graph = build_graph()

# ---------------- PDF ----------------
def generate_pdf(text):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", size=12)

    text = text.encode("latin-1", "replace").decode("latin-1")

    for line in text.split("\n"):
        pdf.multi_cell(0, 8, line)

    file_path = "blog.pdf"
    pdf.output(file_path)

    return file_path

# ---------------- UI ----------------
st.set_page_config(page_title="AI Blog Generator", layout="wide")

st.title("🔥 AI Blog Generator")

topic = st.text_input("Enter topic")

if st.button("Generate Blog"):

    if topic.strip() == "":
        st.warning("Please enter topic")

    else:
        with st.spinner("Generating blog..."):

            result = graph.invoke({
                "topic": topic,
                "plan": "",
                "blog": "",
                "images": []
            })

        # ---------------- BLOG ----------------
        st.subheader("📝 Blog")

        blog_html = result["blog"].replace("\n", "<br>")

        styled_html = f"""
        <div style="background:#3b4c82fc; padding:20px; border-radius:10px; color:white;">
            <h2 style="color:#38bdf8;">{topic}</h2>
            <p style="line-height:1.6;">{blog_html}</p>
        </div>
        """

        st.markdown(styled_html, unsafe_allow_html=True)

        # ---------------- IMAGES (FIXED ROW) ----------------
        st.subheader("🖼️ Images")

        cols = st.columns(3)  # 👈 3 images ek row me

        for i, img_url in enumerate(result["images"]):
            try:
                response = requests.get(img_url, timeout=10)
                img = Image.open(BytesIO(response.content))

                cols[i].image(img, width=200)  # 👈 FIX

            except:
                cols[i].write("❌ Image failed")

        # ---------------- PDF ----------------
        pdf_path = generate_pdf(result["blog"])

        with open(pdf_path, "rb") as f:
            st.download_button(
                label="📥 Download Blog as PDF",
                data=f,
                file_name="blog.pdf",
                mime="application/pdf"
            )
