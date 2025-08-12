import pandas as pd
import json
from typing import List, Dict, Any, Optional
from pathlib import Path
from langchain_community.vectorstores import PGVector
from langchain_community.embeddings import JinaEmbeddings
from langchain_core.documents import Document
from sqlalchemy import create_engine, text
import streamlit as st

from logger import logger, log_vector_operation, log_error_with_context


class VectorStoreHandler:
    """
    Handles vector database operations for menu management.
    """

    def __init__(
        self,
        connection_string: str,
        jina_api_key: str,
        collection_name: str = "documents",
    ):
        """
        Initialize the vector store handler.

        Args:
            connection_string: PostgreSQL connection string for vector database
            jina_api_key: Jina API key for embeddings
            collection_name: Name of the vector collection
        """
        self.connection_string = connection_string
        self.collection_name = collection_name

        # Initialize embeddings
        self.embeddings = JinaEmbeddings(
            jina_api_key=jina_api_key, model_name="jina-embeddings-v2-base-en"
        )

        # Initialize vector store
        self.vectorstore = PGVector(
            collection_name=collection_name,
            connection_string=connection_string,
            embedding_function=self.embeddings,
        )

        logger.info(
            f"Initialized VectorStoreHandler with collection: {collection_name}"
        )

    def clear_collection(self) -> bool:
        """
        Clear all documents from the vector collection.

        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info(f"Clearing collection: {self.collection_name}")
            log_vector_operation(
                "CLEAR", self.collection_name, "Removing all documents"
            )

            # Use SQLAlchemy to clear the collection
            engine = create_engine(self.connection_string)
            with engine.connect() as conn:
                # Delete from both embeddings and documents tables
                conn.execute(
                    text(
                        f"DELETE FROM langchain_pg_embedding WHERE collection_id IN (SELECT uuid FROM langchain_pg_collection WHERE name = '{self.collection_name}')"
                    )
                )
                conn.execute(
                    text(
                        f"DELETE FROM langchain_pg_collection WHERE name = '{self.collection_name}'"
                    )
                )
                conn.commit()

            # Reinitialize the vector store
            self.vectorstore = PGVector(
                collection_name=self.collection_name,
                connection_string=self.connection_string,
                embedding_function=self.embeddings,
            )

            logger.info(f"Successfully cleared collection: {self.collection_name}")
            return True

        except Exception as e:
            log_error_with_context(e, "clear collection")
            logger.error(f"Error clearing collection: {str(e)}")
            return False

    def add_documents_from_dataframe(
        self, df: pd.DataFrame, text_column: str, metadata_columns: List[str] = None
    ) -> bool:
        """
        Add documents to vector store from a pandas DataFrame.

        Args:
            df: DataFrame containing menu data
            text_column: Column name containing the text to embed
            metadata_columns: List of column names to include as metadata

        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info(f"Adding {len(df)} documents from DataFrame")
            log_vector_operation(
                "INSERT", self.collection_name, f"Adding {len(df)} documents"
            )

            documents = []
            metadata_columns = metadata_columns or []

            for _, row in df.iterrows():
                # Get text content
                text_content = str(row[text_column])

                # Build metadata
                metadata = {}
                for col in metadata_columns:
                    if col in row and pd.notna(row[col]):
                        metadata[col] = str(row[col])

                # Create document
                doc = Document(page_content=text_content, metadata=metadata)
                documents.append(doc)

            # Add to vector store
            self.vectorstore.add_documents(documents)

            logger.info(f"Successfully added {len(documents)} documents to collection")
            return True

        except Exception as e:
            log_error_with_context(e, "add documents from DataFrame")
            logger.error(f"Error adding documents: {str(e)}")
            return False

    def add_documents_from_list(
        self, items: List[Dict[str, Any]], text_field: str = "description"
    ) -> bool:
        """
        Add documents to vector store from a list of dictionaries.

        Args:
            items: List of dictionaries containing menu item data
            text_field: Field name containing the text to embed

        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info(f"Adding {len(items)} documents from list")
            log_vector_operation(
                "INSERT", self.collection_name, f"Adding {len(items)} documents"
            )

            documents = []

            for item in items:
                # Get text content
                text_content = str(item.get(text_field, ""))

                # Build metadata (exclude the text field)
                metadata = {
                    k: str(v)
                    for k, v in item.items()
                    if k != text_field and v is not None
                }

                # Create document
                doc = Document(page_content=text_content, metadata=metadata)
                documents.append(doc)

            # Add to vector store
            self.vectorstore.add_documents(documents)

            logger.info(f"Successfully added {len(documents)} documents to collection")
            return True

        except Exception as e:
            log_error_with_context(e, "add documents from list")
            logger.error(f"Error adding documents: {str(e)}")
            return False

    def process_uploaded_file(self, uploaded_file, file_type: str) -> bool:
        """
        Process an uploaded file and add its contents to the vector store.

        Args:
            uploaded_file: Streamlit uploaded file object
            file_type: Type of file ('csv', 'json', 'excel')

        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info(
                f"Processing uploaded file: {uploaded_file.name} (type: {file_type})"
            )

            if file_type == "csv":
                df = pd.read_csv(uploaded_file)
                return self._process_csv_data(df)

            elif file_type == "json":
                data = json.load(uploaded_file)
                return self._process_json_data(data)

            elif file_type in ["excel", "xlsx"]:
                df = pd.read_excel(uploaded_file)
                return self._process_csv_data(df)

            else:
                logger.error(f"Unsupported file type: {file_type}")
                return False

        except Exception as e:
            log_error_with_context(e, f"process uploaded file {uploaded_file.name}")
            logger.error(f"Error processing uploaded file: {str(e)}")
            return False

    def _process_csv_data(self, df: pd.DataFrame) -> bool:
        """Process CSV/Excel data and add to vector store."""
        try:
            # Try to identify text and metadata columns
            text_column = None
            metadata_columns = []

            # Look for common text column names
            text_candidates = ["description", "name", "item", "title", "content"]
            for col in text_candidates:
                if col.lower() in [c.lower() for c in df.columns]:
                    text_column = next(
                        c for c in df.columns if c.lower() == col.lower()
                    )
                    break

            # If no obvious text column, use the first column
            if not text_column:
                text_column = df.columns[0]
                logger.warning(f"No obvious text column found, using: {text_column}")

            # Use all other columns as metadata
            metadata_columns = [col for col in df.columns if col != text_column]

            return self.add_documents_from_dataframe(df, text_column, metadata_columns)

        except Exception as e:
            log_error_with_context(e, "process CSV data")
            return False

    def _process_json_data(self, data: Any) -> bool:
        """Process JSON data and add to vector store."""
        try:
            # Handle different JSON structures
            if isinstance(data, list):
                items = data
            elif isinstance(data, dict):
                # Try to find a list of items in the JSON
                for key in ["items", "menu", "data", "products"]:
                    if key in data and isinstance(data[key], list):
                        items = data[key]
                        break
                else:
                    # If no list found, treat the dict as a single item
                    items = [data]
            else:
                logger.error("JSON data must be a list or dictionary")
                return False

            return self.add_documents_from_list(items)

        except Exception as e:
            log_error_with_context(e, "process JSON data")
            return False

    def search_documents(self, query: str, k: int = 5) -> List[Dict[str, Any]]:
        """
        Search documents in the vector store.

        Args:
            query: Search query
            k: Number of results to return

        Returns:
            List of documents with content and metadata
        """
        try:
            logger.info(f"Searching documents: '{query}' (k={k})")
            log_vector_operation("SEARCH", self.collection_name, f"Query: {query}")

            docs = self.vectorstore.similarity_search(query, k=k)

            results = []
            for doc in docs:
                results.append({"content": doc.page_content, "metadata": doc.metadata})

            logger.info(f"Found {len(results)} documents")
            return results

        except Exception as e:
            log_error_with_context(e, "search documents")
            logger.error(f"Error searching documents: {str(e)}")
            return []

    def get_collection_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the vector collection.

        Returns:
            Dictionary with collection statistics
        """
        try:
            engine = create_engine(self.connection_string)
            with engine.connect() as conn:
                # Get document count
                result = conn.execute(
                    text(f"""
                    SELECT COUNT(*) 
                    FROM langchain_pg_embedding e
                    JOIN langchain_pg_collection c ON e.collection_id = c.uuid
                    WHERE c.name = '{self.collection_name}'
                """)
                )
                doc_count = result.scalar() or 0

                # Get collection info
                result = conn.execute(
                    text(f"""
                    SELECT cmetadata, uuid
                    FROM langchain_pg_collection 
                    WHERE name = '{self.collection_name}'
                """)
                )
                collection_info = result.fetchone()

                stats = {
                    "collection_name": self.collection_name,
                    "document_count": doc_count,
                    "collection_exists": collection_info is not None,
                    "collection_id": str(collection_info[1])
                    if collection_info
                    else None,
                }

                return stats

        except Exception as e:
            log_error_with_context(e, "get collection stats")
            logger.error(f"Error getting collection stats: {str(e)}")
            return {
                "collection_name": self.collection_name,
                "document_count": 0,
                "collection_exists": False,
                "error": str(e),
            }

    def replace_menu_data(self, uploaded_file, file_type: str) -> bool:
        """
        Replace all menu data with new uploaded data.

        Args:
            uploaded_file: Streamlit uploaded file object
            file_type: Type of file ('csv', 'json', 'excel')

        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info(f"Replacing menu data with: {uploaded_file.name}")

            # Step 1: Clear existing data
            if not self.clear_collection():
                return False

            # Step 2: Add new data
            if not self.process_uploaded_file(uploaded_file, file_type):
                return False

            logger.info("Successfully replaced menu data")
            return True

        except Exception as e:
            log_error_with_context(e, "replace menu data")
            logger.error(f"Error replacing menu data: {str(e)}")
            return False
