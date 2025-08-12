import streamlit as st
import os
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
import PyPDF2
import io

from vector_store.vector_handler import VectorStoreHandler
from logger import logger, log_vector_operation, log_error_with_context

# Load environment variables
load_dotenv()

# Page configuration
st.set_page_config(
    page_title="Upload Menu - Restaurant AI Agent", page_icon="📤", layout="wide"
)


@st.cache_resource
def get_vector_handler():
    """Initialize vector store handler (cached)."""
    try:
        jina_api_key = os.getenv("JINA_API_KEY")
        pg_host = os.getenv("PG_HOST")
        pg_user = os.getenv("PG_USER")
        pg_password = os.getenv("PG_PASSWORD")
        pg_port = os.getenv("PG_PORT", "5432")
        collection_name = os.getenv("COLLECTION_NAME", "documents")

        # Validate required environment variables
        required_vars = {
            "JINA_API_KEY": jina_api_key,
            "PG_HOST": pg_host,
            "PG_USER": pg_user,
            "PG_PASSWORD": pg_password,
        }

        missing_vars = [var for var, value in required_vars.items() if not value]
        if missing_vars:
            st.error(f"Missing environment variables: {', '.join(missing_vars)}")
            return None

        # Create connection string for vector database
        vector_db_connection_string = (
            f"postgresql://{pg_user}:{pg_password}@{pg_host}:{pg_port}/vector_db"
        )

        # Initialize vector handler
        handler = VectorStoreHandler(
            connection_string=vector_db_connection_string,
            jina_api_key=jina_api_key,
            collection_name=collection_name,
        )

        logger.info("Successfully initialized vector store handler")
        return handler

    except Exception as e:
        log_error_with_context(e, "vector handler initialization")
        st.error(f"Failed to initialize vector store handler: {str(e)}")
        return None


def extract_text_from_pdf(uploaded_file):
    """
    Extract text content from PDF file.
    
    Args:
        uploaded_file: Streamlit UploadedFile object
        
    Returns:
        tuple: (success: bool, text_content: str or error_message: str)
    """
    try:
        # Read PDF
        pdf_reader = PyPDF2.PdfReader(io.BytesIO(uploaded_file.getvalue()))
        
        # Extract text from all pages
        full_text = ""
        page_contents = []
        
        for page_num, page in enumerate(pdf_reader.pages, 1):
            try:
                page_text = page.extract_text()
                if page_text and page_text.strip():
                    # Clean up the text
                    page_text = page_text.strip()
                    page_contents.append({
                        'page_num': page_num,
                        'text': page_text,
                        'char_count': len(page_text)
                    })
                    full_text += f"\n--- Page {page_num} ---\n{page_text}\n"
                    
            except Exception as e:
                logger.warning(f"Could not extract text from page {page_num}: {str(e)}")
                continue
        
        if not full_text.strip():
            return False, "No readable text content found in PDF"
            
        logger.info(f"Successfully extracted {len(full_text)} characters from {len(page_contents)} pages")
        return True, full_text.strip()
        
    except Exception as e:
        error_msg = f"Error extracting text from PDF: {str(e)}"
        logger.error(error_msg)
        return False, error_msg


def create_langchain_documents(text_content, file_name):
    """
    Create LangChain Document objects from extracted text.
    
    Args:
        text_content: Extracted text content
        file_name: Original filename
        
    Returns:
        list: List of LangChain Document objects
    """
    try:
        # Import LangChain Document class
        try:
            from langchain.schema import Document
        except ImportError:
            try:
                from langchain_core.documents import Document
            except ImportError:
                # Fallback - create a simple document-like object
                class Document:
                    def __init__(self, page_content, metadata=None):
                        self.page_content = page_content
                        self.metadata = metadata or {}
        
        # Split text into manageable chunks (roughly by pages or sections)
        pages = text_content.split("--- Page ")
        documents = []
        
        for i, page_content in enumerate(pages):
            if page_content.strip():
                # Clean up page content
                if i > 0:  # Skip the first empty split
                    # Extract page number if present
                    lines = page_content.split('\n')
                    if lines and lines[0].strip().endswith(' ---'):
                        page_num = lines[0].replace(' ---', '').strip()
                        content = '\n'.join(lines[1:]).strip()
                    else:
                        page_num = str(i)
                        content = page_content.strip()
                else:
                    page_num = "1"
                    content = page_content.strip()
                
                if content:
                    doc = Document(
                        page_content=content,
                        metadata={
                            "source": file_name,
                            "page": page_num,
                            "upload_timestamp": datetime.now().isoformat(),
                            "document_type": "menu_pdf"
                        }
                    )
                    documents.append(doc)
        
        logger.info(f"Created {len(documents)} LangChain documents from PDF")
        return documents
        
    except Exception as e:
        error_msg = f"Error creating LangChain documents: {str(e)}"
        logger.error(error_msg)
        return []


def display_pdf_info():
    """Display PDF upload information and guidelines."""
    st.markdown("### 📄 PDF Upload Guidelines")
    
    # Emphasize selectable text requirement
    
    st.markdown("""
    #### ✅ How to check if your PDF has selectable text:
    
    1. **Open your PDF** in any PDF viewer
    2. **Try to select text** by clicking and dragging over words
    3. **If you can highlight and copy text** → ✅ Your PDF will work!
    4. **If you can't select text** → ❌ Your PDF won't work (it's an image)
    
    ---
    """)


def validate_pdf_file(uploaded_file):
    """Validate the uploaded PDF file."""
    try:
        # Check file size (50MB limit)
        file_size = len(uploaded_file.getvalue())
        max_size = 50 * 1024 * 1024  # 50MB in bytes
        
        if file_size > max_size:
            return False, f"File size ({file_size / (1024*1024):.1f}MB) exceeds 50MB limit"
        
        # Try to read PDF
        pdf_reader = PyPDF2.PdfReader(io.BytesIO(uploaded_file.getvalue()))
        
        # Check if PDF has pages
        num_pages = len(pdf_reader.pages)
        if num_pages == 0:
            return False, "PDF file appears to be empty (no pages found)"
        
        # Try to extract some text to verify it's readable
        text_found = False
        total_text = ""
        
        for i, page in enumerate(pdf_reader.pages[:min(3, num_pages)]):  # Check first 3 pages
            try:
                page_text = page.extract_text()
                if page_text and page_text.strip():
                    text_found = True
                    total_text += page_text[:200]  # First 200 chars for preview
                    break
            except:
                continue
        
        if not text_found:
            return False, "❌ CRITICAL ERROR: Could not extract selectable text from PDF. This PDF appears to be image-only. Please use a PDF where you can select/copy text, or convert your image PDF using OCR software."
        
        return True, f"Valid PDF with {num_pages} pages and extractable text content"
        
    except Exception as e:
        return False, f"Error reading PDF file: {str(e)}"


def preview_pdf_content(uploaded_file):
    """Preview the PDF content."""
    try:
        pdf_reader = PyPDF2.PdfReader(io.BytesIO(uploaded_file.getvalue()))
        num_pages = len(pdf_reader.pages)
        
        st.markdown("#### 📄 PDF Preview")
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Pages", num_pages)
        with col2:
            file_size = len(uploaded_file.getvalue()) / (1024 * 1024)
            st.metric("File Size", f"{file_size:.1f} MB")
        with col3:
            st.metric("File Name", uploaded_file.name)
        
        # Extract and show text from first few pages
        st.markdown("#### 📖 Content Preview")
        
        preview_text = ""
        pages_with_text = 0
        
        for i, page in enumerate(pdf_reader.pages[:min(3, num_pages)]):
            try:
                page_text = page.extract_text()
                if page_text and page_text.strip():
                    preview_text += f"\n--- Page {i+1} ---\n{page_text[:500]}...\n"
                    pages_with_text += 1
            except:
                continue
        
        if preview_text:
            st.text_area(
                f"Text content from first {pages_with_text} pages:",
                preview_text,
                height=300,
                disabled=True
            )
        else:
            st.warning("Could not extract readable text from the first few pages.")
            
        # Show PDF structure info
        with st.expander("📊 Document Information"):
            try:
                if pdf_reader.metadata:
                    st.markdown("**PDF Metadata:**")
                    for key, value in pdf_reader.metadata.items():
                        if value:
                            st.write(f"- **{key}**: {value}")
                else:
                    st.info("No metadata available")
            except:
                st.info("Could not read PDF metadata")
                
    except Exception as e:
        st.error(f"Error previewing PDF: {str(e)}")


def upload_pdf_to_vector_store(vector_handler, uploaded_file, replace_data):
    """
    Process PDF file and upload to vector store.
    
    Args:
        vector_handler: VectorStoreHandler instance
        uploaded_file: Streamlit UploadedFile object
        replace_data: Boolean indicating whether to replace existing data
        
    Returns:
        tuple: (success: bool, error_message: str)
    """
    try:
        # Step 1: Extract text from PDF
        st.info("📄 Extracting text from PDF...")
        success, text_content = extract_text_from_pdf(uploaded_file)
        
        if not success:
            return False, f"PDF text extraction failed: {text_content}"
        
        # Step 2: Create LangChain documents
        st.info("📝 Creating document objects...")
        documents = create_langchain_documents(text_content, uploaded_file.name)
        
        if not documents:
            return False, "Failed to create document objects from PDF content"
        
        # Step 3: Clear existing data if requested
        if replace_data:
            st.info("🧹 Clearing existing menu data...")
            clear_success = vector_handler.clear_collection()
            if not clear_success:
                return False, "Failed to clear existing menu data"
        
        # Step 4: Add documents to vector store
        st.info("🚀 Adding documents to vector database...")
        
        # Try to access the underlying vector store (PGVector)
        vector_store = None
        
        # Common attribute names where the vector store might be stored
        for attr_name in ['vector_store', 'vectorstore', 'store', 'db', 'pgvector']:
            if hasattr(vector_handler, attr_name):
                potential_store = getattr(vector_handler, attr_name)
                if potential_store and hasattr(potential_store, 'add_documents'):
                    vector_store = potential_store
                    logger.info(f"Found vector store at attribute: {attr_name}")
                    break
        
        if not vector_store:
            return False, "Could not access the underlying PGVector store from VectorStoreHandler. Please check that your handler exposes the vector store as an attribute."
        
        # Generate unique IDs for documents
        import uuid
        doc_ids = [str(uuid.uuid4()) for _ in documents]
        
        # Add IDs to document metadata
        for i, doc in enumerate(documents):
            doc.metadata['id'] = doc_ids[i]
        
        try:
            # Use PGVector's add_documents method
            logger.info(f"Adding {len(documents)} documents to PGVector with IDs")
            vector_store.add_documents(documents, ids=doc_ids)
            
            logger.info(f"Successfully uploaded {len(documents)} documents to vector database")
            return True, f"Successfully uploaded {len(documents)} document chunks to vector database"
            
        except Exception as e:
            # Try without IDs if the above fails
            logger.warning(f"add_documents with IDs failed: {str(e)}, trying without IDs")
            try:
                vector_store.add_documents(documents)
                logger.info(f"Successfully uploaded {len(documents)} documents without explicit IDs")
                return True, f"Successfully uploaded {len(documents)} document chunks to vector database"
            except Exception as e2:
                return False, f"Failed to add documents to vector store. Error with IDs: {str(e)}, Error without IDs: {str(e2)}"
            
    except Exception as e:
        error_msg = f"Upload process failed: {str(e)}"
        logger.error(error_msg)
        return False, error_msg


def main():
    """Main upload menu function."""

    logger.info("Loading PDF upload menu page")

    # Header
    st.title("📤 Upload Menu PDF")
    st.markdown("Upload your restaurant's PDF menu for the AI assistant")
    
    # Add prominent warning about text selection
    st.warning("⚠️ **BEFORE UPLOADING**: Make sure you can select and copy text from your PDF! Image-only PDFs will not work.")

    # Initialize vector handler
    vector_handler = get_vector_handler()

    if not vector_handler:
        st.error(
            "⚠️ Could not initialize vector store handler. Please check your configuration."
        )
        return

    # Get current collection stats
    stats = vector_handler.get_collection_stats()

    # Sidebar with current status
    with st.sidebar:
        st.markdown("### 📊 Current Status")

        if stats.get("collection_exists", False):
            st.success("✅ Vector Collection Active")
            st.metric("Documents in Collection", stats.get("document_count", 0))
            st.markdown(f"**Collection:** `{stats.get('collection_name', 'Unknown')}`")
        else:
            st.warning("⚠️ No Vector Collection Found")
            st.info("Upload PDF menu to create the collection")

        st.markdown("---")

        st.markdown("### 🔧 Collection Management")

        if st.button("🧹 Clear All Menu Data", type="secondary"):
            if stats.get("document_count", 0) > 0:
                with st.spinner("Clearing collection..."):
                    success = vector_handler.clear_collection()

                if success:
                    st.success("✅ Menu data cleared successfully!")
                    st.rerun()
                else:
                    st.error("❌ Failed to clear menu data")
            else:
                st.info("Collection is already empty")

        if st.button("🔄 Refresh Status"):
            st.rerun()

        st.markdown("---")

        st.markdown("### 💡 Tips")
        st.markdown("""
        - **MUST HAVE**: Selectable text (not image-only)
        - Upload replaces ALL existing menu data
        - Test text selection before uploading
        - Include item names and descriptions
        - File size limit: 50MB
        - Digital PDFs work best
        """)
    

    # Main content area
    col1, col2 = st.columns([2, 1])

    with col1:
        st.markdown("### 📁 Upload New Menu PDF")

        # File uploader - PDF only
        uploaded_file = st.file_uploader(
            "Choose a PDF menu file",
            type=["pdf"],
            help="⚠️ IMPORTANT: Upload only PDF files where text can be selected/copied. Image-only PDFs will not work!"
        )

        if uploaded_file is not None:
            st.success(f"📄 PDF uploaded: **{uploaded_file.name}**")

            # Validate PDF
            is_valid, validation_message = validate_pdf_file(uploaded_file)

            if is_valid:
                st.success(f"✅ {validation_message}")

                # Preview PDF content
                with st.expander("👀 Preview PDF Content", expanded=True):
                    preview_pdf_content(uploaded_file)

                # Upload options
                st.markdown("#### 🚀 Upload Options")

                col_a, col_b = st.columns(2)

                with col_a:
                    replace_data = st.checkbox(
                        "🔄 Replace existing menu data",
                        value=True,
                        help="Clear existing data before uploading new PDF"
                    )

                with col_b:
                    confirm_upload = st.checkbox(
                        "✅ Confirm upload",
                        help="Confirm that you want to proceed with the PDF upload"
                    )

                # Upload button
                if st.button(
                    "📤 Upload PDF Menu", type="primary", disabled=not confirm_upload
                ):
                    progress_container = st.container()
                    
                    with progress_container:
                        # Process PDF and upload to vector store
                        success, error_message = upload_pdf_to_vector_store(
                            vector_handler, uploaded_file, replace_data
                        )

                    if success:
                        st.success("🎉 PDF menu uploaded successfully!")
                        st.balloons()

                        # Show updated stats
                        new_stats = vector_handler.get_collection_stats()
                        st.info(
                            f"📊 Collection now contains {new_stats.get('document_count', 0)} documents"
                        )

                        # Log the upload
                        log_vector_operation(
                            "UPLOAD",
                            stats.get("collection_name", "documents"),
                            f"PDF File: {uploaded_file.name}, Replace: {replace_data}"
                        )

                        # Refresh page after a delay
                        st.rerun()
                    else:
                        st.error(f"❌ Failed to upload PDF menu: {error_message}")
                        st.error("💡 **Troubleshooting tips:**")
                        st.error("- Check that your VectorStoreHandler has document upload methods")
                        st.error("- Verify your vector database connection")
                        st.error("- Check the logs for detailed error information")

            else:
                st.error(f"❌ {validation_message}")

    with col2:
        # Display PDF information
        with st.container():
            display_pdf_info()

    # Test search functionality
    if stats.get("document_count", 0) > 0:
        st.markdown("---")
        st.markdown("### 🔍 Test Menu Search")
        st.markdown("Test the uploaded PDF menu data with a search query")

        test_query = st.text_input(
            "Enter a search query:",
            placeholder="e.g., pizza, vegetarian, dessert, pasta",
            help="Search for menu items to test the vector database"
        )

        col_search, col_results = st.columns([1, 2])

        with col_search:
            num_results = st.slider("Number of results", 1, 10, 5)

            if st.button("🔍 Search Menu") and test_query:
                with st.spinner("Searching PDF menu..."):
                    results = vector_handler.search_documents(test_query, num_results)

                if results:
                    st.success(f"Found {len(results)} results")
                else:
                    st.warning("No results found")

        with col_results:
            if test_query and "results" in locals() and results:
                st.markdown("#### 📋 Search Results")

                for i, result in enumerate(results, 1):
                    with st.expander(f"Result {i}", expanded=i <= 3):
                        st.markdown("**Content:**")
                        st.write(result["content"])

                        if result["metadata"]:
                            st.markdown("**Metadata:**")
                            for key, value in result["metadata"].items():
                                st.write(f"- **{key}:** {value}")

    # Footer
    st.markdown("---")
    st.markdown(f"📅 **Last Updated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    if stats.get("document_count", 0) > 0:
        st.info(
            "💡 PDF menu data is now available for the AI chat assistant. Go to the Chat App to test it!"
        )


if __name__ == "__main__":
    main()