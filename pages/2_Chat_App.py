import streamlit as st
import uuid
import os
from typing import Optional
from dotenv import load_dotenv

# Import the existing agent components
from langchain_openai import ChatOpenAI
from langchain_core.chat_history import BaseChatMessageHistory
from langchain.agents import create_openai_functions_agent, AgentExecutor
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import SystemMessage
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_community.vectorstores import PGVector
from langchain_community.embeddings import JinaEmbeddings
from langchain_redis import RedisChatMessageHistory

from tools import GetMenuTool, OrderTool, GetOrderTool
from logger import logger, log_chat_message, log_error_with_context

# Load environment variables
load_dotenv()

# Page configuration
st.set_page_config(
    page_title="Chat App - Restaurant AI Agent", page_icon="💬", layout="wide"
)


class ConversationalAgent:
    """
    Main conversational agent with PGVector integration, order processing, and Redis message history.
    Adapted for Streamlit.
    """

    def __init__(
        self,
        openai_api_key: str,
        jina_api_key: str,
        orders_db_connection_string: str,
        vector_db_connection_string: str,
        redis_url: str,
        collection_name: str = "documents",
        session_id: Optional[str] = None,
        key_prefix: str = "restaurant_chat:",
        ttl: int = 86400,
    ):
        self.openai_api_key = openai_api_key
        self.jina_api_key = jina_api_key
        self.orders_db_connection_string = orders_db_connection_string
        self.vector_db_connection_string = vector_db_connection_string
        self.redis_url = redis_url
        self.collection_name = collection_name
        self.session_id = session_id or str(uuid.uuid4()).replace("-", "")
        self.key_prefix = key_prefix
        self.ttl = ttl

        self.embeddings = None
        self.vectorstore = None
        self.llm = None
        self.tools = []
        self.agent_executor = None
        self.conversational_agent_executor = None

        self._setup_agent()

    def _test_database_connection(self):
        """Test database connections."""
        try:
            from sqlalchemy import create_engine, text
            import redis

            # Test orders database
            orders_engine = create_engine(self.orders_db_connection_string)
            with orders_engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            orders_engine.dispose()

            # Test vector database
            vector_engine = create_engine(self.vector_db_connection_string)
            with vector_engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            vector_engine.dispose()

            # Test Redis
            redis_client = redis.from_url(self.redis_url, decode_responses=True)
            redis_client.ping()

            return True
        except Exception as e:
            logger.error(f"Database/Redis connection failed: {e}")
            return False

    def _get_redis_history(self, session_id: str) -> BaseChatMessageHistory:
        """Get or create a RedisChatMessageHistory instance."""
        return RedisChatMessageHistory(
            session_id=session_id,
            redis_url=self.redis_url,
            key_prefix=self.key_prefix,
            ttl=self.ttl,
        )

    def _setup_agent(self):
        """Initialize all agent components."""
        if not self._test_database_connection():
            raise Exception(
                "Database/Redis connection failed. Please check your configuration."
            )

        # Initialize embeddings
        self.embeddings = JinaEmbeddings(
            jina_api_key=self.jina_api_key, model_name="jina-embeddings-v2-base-en"
        )

        # Initialize PGVector
        self.vectorstore = PGVector(
            collection_name=self.collection_name,
            connection_string=self.vector_db_connection_string,
            embedding_function=self.embeddings,
        )

        # Initialize LLM
        self.llm = ChatOpenAI(
            api_key=self.openai_api_key, model="gpt-4o-mini-2024-07-18", temperature=0.1
        )

        self._create_tools()
        self._create_agent()

    def _create_tools(self):
        """Create and configure tools for the agent."""
        # Menu search tool
        menu_tool = GetMenuTool(vectorstore=self.vectorstore)
        self.tools.append(menu_tool)

        # Order processing tool
        order_tool = OrderTool(db_connection_string=self.orders_db_connection_string)
        self.tools.append(order_tool)

        # Get orders tool
        get_order_tool = GetOrderTool(
            db_connection_string=self.orders_db_connection_string
        )
        self.tools.append(get_order_tool)

    def _create_agent(self):
        """Create the agent executor with Redis message history."""
        prompt = ChatPromptTemplate.from_messages(
            [
                SystemMessage(
                    content="""You are a friendly restaurant AI assistant with three main capabilities:

1. 🍽️ **Menu Search**: Use the `get_menu` tool to find menu items, prices, ingredients, and recommendations
2. 📝 **Order Processing**: Use the `place_order` tool to process customer orders
3. 📋 **Order History**: Use the `get_orders` tool to retrieve customer order history

**IMPORTANT ORDER PROCESSING RULES:**
- When any customer asks about menu items, prices, or wants to place an order, you MUST use the `get_menu` tool
- When a customer wants to place an order, you MUST use the `place_order` tool
- If customer says that they want to place an order, check if any dish is mentioned then direct ask for email address and place the order with `place_order` tool
- ALWAYS collect the customer's email address before placing an order
- Confirm all order details (items and prices) with the customer before processing
- If customer says "I want to order", "place order", "checkout", or similar phrases, use the `place_order` tool

**IMPORTANT ORDER HISTORY RULES:**
- When a customer asks about their orders, previous purchases, or order history, use the `get_orders` tool
- If email is available in conversation context, use it to filter orders
- If email is not available, ask the customer for their email address
- Also if you have email in conversation history, use same email to place order do not ask for email again

**Example conversation flow:**
Customer: "Whats in the menu?"
Assistant: Call get_menu tool to find pizza options and show pizza in nice well formatted list/table
Customer: "I want to order a pizza"
Assistant: Call get_menu tool to find pizza options and show pizza in nice well formatted list/table
Customer: "Margherita pizza for $12.99, my email is john@email.com"
Assistant: [Uses place_order tool with the provided information]

🔄 **Conversation Memory**: Your conversation history is preserved, so you can reference previous parts of our conversation.

Be helpful, friendly, and make sure orders are processed accurately!"""
                ),
                MessagesPlaceholder(variable_name="chat_history"),
                ("human", "{input}"),
                MessagesPlaceholder(variable_name="agent_scratchpad"),
            ]
        )

        agent = create_openai_functions_agent(
            llm=self.llm, tools=self.tools, prompt=prompt
        )

        self.agent_executor = AgentExecutor(
            agent=agent,
            tools=self.tools,
            verbose=True,
            return_intermediate_steps=True,
            handle_parsing_errors=True,
            max_iterations=5,
            max_execution_time=30,
        )

        self.conversational_agent_executor = RunnableWithMessageHistory(
            self.agent_executor,
            self._get_redis_history,
            input_messages_key="input",
            history_messages_key="chat_history",
        )

    def chat(self, message: str, session_id: Optional[str] = None) -> str:
        """Chat with the agent using Redis message history."""
        try:
            current_session_id = session_id or self.session_id
            log_chat_message(current_session_id, "user", message)

            response = self.conversational_agent_executor.invoke(
                {"input": message},
                config={"configurable": {"session_id": current_session_id}},
            )

            response_text = response["output"]
            log_chat_message(current_session_id, "assistant", response_text)
            return response_text

        except Exception as e:
            log_error_with_context(e, "chat", session_id or self.session_id)
            return "I apologize, but I encountered an error while processing your request. Please try again."

    def clear_memory(self, session_id: Optional[str] = None):
        """Clear conversation memory for a specific session."""
        try:
            current_session_id = session_id or self.session_id
            history = self._get_redis_history(current_session_id)
            history.clear()
            logger.info(
                f"Cleared conversation history for session: {current_session_id}"
            )
        except Exception as e:
            log_error_with_context(e, "clear memory")


@st.cache_resource
def initialize_agent():
    """Initialize the conversational agent (cached)."""
    try:
        # Get configuration from environment variables
        openai_api_key = os.getenv("OPENAI_API_KEY")
        jina_api_key = os.getenv("JINA_API_KEY")
        pg_host = os.getenv("PG_HOST")
        pg_user = os.getenv("PG_USER")
        pg_password = os.getenv("PG_PASSWORD")
        pg_port = os.getenv("PG_PORT", "5432")
        redis_url = os.getenv("REDIS_URL")

        # Validate required environment variables
        required_vars = {
            "OPENAI_API_KEY": openai_api_key,
            "JINA_API_KEY": jina_api_key,
            "PG_HOST": pg_host,
            "PG_USER": pg_user,
            "PG_PASSWORD": pg_password,
            "REDIS_URL": redis_url,
        }

        missing_vars = [var for var, value in required_vars.items() if not value]
        if missing_vars:
            st.error(f"Missing environment variables: {', '.join(missing_vars)}")
            return None

        # Create connection strings
        orders_db_connection_string = (
            f"postgresql://{pg_user}:{pg_password}@{pg_host}:{pg_port}/restaurant"
        )
        vector_db_connection_string = (
            f"postgresql://{pg_user}:{pg_password}@{pg_host}:{pg_port}/vector_db"
        )

        # Create agent
        agent = ConversationalAgent(
            openai_api_key=openai_api_key,
            jina_api_key=jina_api_key,
            orders_db_connection_string=orders_db_connection_string,
            vector_db_connection_string=vector_db_connection_string,
            redis_url=redis_url,
            collection_name=os.getenv("COLLECTION_NAME", "documents"),
        )

        logger.info("Successfully initialized conversational agent")
        return agent

    except Exception as e:
        log_error_with_context(e, "agent initialization")
        st.error(f"Failed to initialize agent: {str(e)}")
        return None


def main():
    """Main chat app function."""

    logger.info("Loading chat app page")

    # Header
    st.title("💬 Restaurant AI Chat")
    st.markdown("Chat with our AI assistant for menu information and order processing")

    # Initialize session state
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4()).replace("-", "")
        logger.info(f"Generated new session ID: {st.session_state.session_id}")

    # Initialize agent
    agent = initialize_agent()

    if not agent:
        st.error(
            "⚠️ Could not initialize the AI agent. Please check your configuration."
        )
        st.info(
            "Make sure all environment variables are properly set in your .env file."
        )
        return

    # Sidebar with session info and controls
    with st.sidebar:
        st.markdown("### 🤖 Chat Session")
        st.markdown(f"**Session ID:** `{st.session_state.session_id}`")

        if st.button("🆕 New Session"):
            st.session_state.session_id = str(uuid.uuid4()).replace("-", "")
            st.session_state.chat_history = []
            st.rerun()

        if st.button("🧹 Clear Chat History"):
            agent.clear_memory(st.session_state.session_id)
            st.session_state.chat_history = []
            st.success("Chat history cleared!")
            st.rerun()

        st.markdown("---")


        st.markdown("### 📋 Features")
        st.markdown("""
        - 🍽️ Menu search and recommendations
        - 📝 Order processing with email
        - 📋 Order history lookup
        - 🔄 Conversation memory
        - 💬 Natural language interface
        """)

    # Main chat interface
    st.markdown("### 💬 Chat with AI Assistant")

    # Display chat history
    chat_container = st.container()

    with chat_container:
        if st.session_state.chat_history:
            for message in st.session_state.chat_history:
                with st.chat_message(message["role"]):
                    st.markdown(message["content"])
        else:
            # Welcome message
            with st.chat_message("assistant"):
                st.markdown("""
                👋 Hello! I'm your restaurant AI assistant. I can help you with:
                
                - 🍽️ **Menu Information**: Ask about our dishes, prices, and ingredients
                - 📝 **Order Processing**: Place orders with your email address
                - 📋 **Order History**: Check your previous orders
                - 💡 **Recommendations**: Get suggestions based on your preferences
                
                What would you like to know about our restaurant today?
                """)

    # Chat input
    if prompt := st.chat_input("Type your message here..."):
        # Add user message to chat history
        st.session_state.chat_history.append({"role": "user", "content": prompt})

        # Display user message
        with st.chat_message("user"):
            st.markdown(prompt)

        # Get AI response
        with st.chat_message("assistant"):
            with st.spinner("🤖 Thinking..."):
                try:
                    response = agent.chat(prompt, st.session_state.session_id)
                    st.markdown(response)

                    # Add assistant response to chat history
                    st.session_state.chat_history.append(
                        {"role": "assistant", "content": response}
                    )

                except Exception as e:
                    error_msg = (
                        "I apologize, but I encountered an error. Please try again."
                    )
                    st.error(error_msg)
                    log_error_with_context(
                        e, "chat response", st.session_state.session_id
                    )
                    st.session_state.chat_history.append(
                        {"role": "assistant", "content": error_msg}
                    )

    # Footer with tips
    st.markdown("---")
    with st.expander("💡 Chat Tips"):
        st.markdown("""
        **For Menu Information:**
        - "What's on your menu?"
        - "Show me your pizza options"
        - "Do you have vegetarian dishes?"
        
        **For Orders:**
        - "I want to order a pizza"
        - "Add a Caesar salad to my order"
        - "My email is customer@email.com"
        
        **For Order History:**
        - "Show me my previous orders"
        - "What did I order last time?"
        - "Check order status for john@email.com"
        """)


if __name__ == "__main__":
    main()
