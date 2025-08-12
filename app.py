import streamlit as st
import os
from dotenv import load_dotenv
from logger import logger

load_dotenv()

# Page configuration
st.set_page_config(
    page_title="Restaurant AI Agent",
    page_icon="🍽️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS for better styling
st.markdown(
    """
<style>
    .main-header {
        background: linear-gradient(90deg, #FF6B35 0%, #F7931E 100%);
        padding: 1rem;
        border-radius: 10px;
        margin-bottom: 2rem;
    }
    .main-header h1 {
        color: white;
        margin: 0;
        text-align: center;
    }
    .sidebar .sidebar-content {
        background-color: #f8f9fa;
    }
    .metric-card {
        background: white;
        padding: 1rem;
        border-radius: 10px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        margin: 0.5rem 0;
    }
    .status-badge {
        padding: 0.25rem 0.5rem;
        border-radius: 15px;
        font-size: 0.8rem;
        font-weight: bold;
    }
    .status-success {
        background-color: #d4edda;
        color: #155724;
    }
    .status-error {
        background-color: #f8d7da;
        color: #721c24;
    }
    .status-warning {
        background-color: #fff3cd;
        color: #856404;
    }
</style>
""",
    unsafe_allow_html=True,
)


def check_environment_variables():
    """Check if all required environment variables are set."""
    required_vars = [
        "OPENAI_API_KEY",
        "JINA_API_KEY",
        "PG_HOST",
        "PG_USER",
        "PG_PASSWORD",
        "REDIS_URL",
    ]

    missing_vars = []
    for var in required_vars:
        if not os.getenv(var):
            missing_vars.append(var)

    return missing_vars


def main():
    """Main application function."""

    # Header
    st.markdown(
        """
    <div class="main-header">
        <h1>🍽️ Restaurant AI Agent</h1>
    </div>
    """,
        unsafe_allow_html=True,
    )

    # Sidebar
    with st.sidebar:
        # st.image(
        #     "https://via.placeholder.com/300x150/FF6B35/FFFFFF?text=Restaurant+AI",
        #     caption="AI-Powered Restaurant Assistant",
        # )

        st.markdown("### 🚀 Application Features")
        st.markdown("""
        - 📊 **Dashboard**: Analytics and insights
        - 💬 **Chat App**: AI conversation interface
        - 📤 **Upload Menu**: Menu data management
        """)

        st.markdown("---")

        # Environment status
        st.markdown("### 🔧 System Status")
        missing_vars = check_environment_variables()

        if not missing_vars:
            st.markdown(
                '<span class="status-badge status-success">✅ Environment Ready</span>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<span class="status-badge status-error">❌ Missing Environment Variables</span>',
                unsafe_allow_html=True,
            )
            with st.expander("Missing Variables"):
                for var in missing_vars:
                    st.write(f"- {var}")

        # Database status (placeholder)
        st.markdown(
            '<span class="status-badge status-warning">⏳ Database Connection</span>',
            unsafe_allow_html=True,
        )

        st.markdown("---")

        # Quick stats (placeholder)
        st.markdown("### 📈 Quick Stats")
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Active Sessions", "12", delta="2")
        with col2:
            st.metric("Orders Today", "34", delta="7")

    # Main content area
    st.markdown("""
    ## Welcome to the Restaurant AI Agent! 👋
    
    This application helps you manage your restaurant operations with AI-powered tools:
    
    ### 🎯 What You Can Do:
    
    **📊 Dashboard**
    - View restaurant analytics and performance metrics
    - Monitor order trends and customer insights
    - Track revenue and popular menu items
    
    **💬 Chat App**  
    - Interact with the AI assistant for menu queries
    - Process customer orders through conversational interface
    - Get menu recommendations and item details
    - View order history and customer information
    
    **📤 Upload Menu**
    - Upload new menu data (CSV, JSON, Excel)
    - Replace existing menu items in the vector database
    - Manage menu categories and pricing
    - Update item descriptions and availability
    
    ### 🚀 Getting Started:
    
    1. **Check System Status**: Ensure all environment variables are configured (see sidebar)
    2. **Upload Menu Data**: Go to "Upload Menu" to add your restaurant's menu
    3. **Start Chatting**: Use "Chat App" to interact with the AI assistant
    4. **Monitor Performance**: Check "Dashboard" for analytics and insights
    
    ### 🔧 Technical Features:
    
    - **Vector Database**: Menu items stored and searched using semantic similarity
    - **Conversation Memory**: Chat history maintained across sessions using Redis
    - **Order Management**: Complete order processing and tracking system
    - **Multi-Database**: Separate databases for orders and vector embeddings
    - **Async Support**: Handles concurrent chat sessions efficiently
    
    ---
    
    **👈 Use the sidebar to navigate between pages**
    """)

    # Footer
    st.markdown("---")
    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown("**🛠️ Built with:**")
        st.markdown("- Streamlit")
        st.markdown("- LangChain")
        st.markdown("- OpenAI GPT Models")

    with col2:
        st.markdown("**🗄️ Databases:**")
        st.markdown("- PostgreSQL + pgvector")
        st.markdown("- Redis")

    with col3:
        st.markdown("**🔍 AI Features:**")
        st.markdown("- Semantic search")
        st.markdown("- Conversation memory")
        st.markdown("- Order processing")


if __name__ == "__main__":
    logger.info("Starting Restaurant AI Agent application")
    main()
