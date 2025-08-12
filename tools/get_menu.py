from typing import List
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool
from langchain_community.vectorstores import PGVector
from logger import logger, log_vector_operation, log_error_with_context


class DocumentQuery(BaseModel):
    """Input schema for document search queries."""

    query: str = Field(description="The search query to find relevant menu items")
    k: int = Field(default=5, description="Number of menu items to retrieve")


class GetMenuTool(BaseTool):
    """
    Custom tool for querying restaurant menu from PGVector database.

    This tool searches the vector database for relevant menu items based on user queries.
    It's used when customers ask about menu items, prices, ingredients, or recommendations.
    """

    name: str = "get_menu"
    description: str = """
    Search and retrieve relevant menu items from the restaurant's database.
    Use this tool when users ask questions like:
    - "What do you have for dinner?"
    - "Show me your pizza options"
    - "What vegetarian dishes do you offer?"
    - "What's the price of pasta?"
    - "Do you have any desserts?"
    
    This tool returns menu items with descriptions, prices, and availability.
    """
    vectorstore: PGVector
    args_schema: type[BaseModel] = DocumentQuery

    class Config:
        arbitrary_types_allowed = True

    def _run(self, query: str, k: int = 5) -> str:
        """
        Execute the menu search.

        Args:
            query: Search query for menu items
            k: Number of items to retrieve

        Returns:
            Formatted string with menu items and details
        """
        try:
            logger.info(f"Searching menu for query: '{query}' (k={k})")
            log_vector_operation("SEARCH", "menu", f"Query: {query}, k={k}")

            # Perform similarity search
            docs = self.vectorstore.similarity_search(query, k=k)

            if not docs:
                logger.warning(f"No menu items found for query: '{query}'")
                return "No relevant menu items found for your query. Please try a different search term or ask about our general menu categories."

            # Format results
            results = []
            for i, doc in enumerate(docs, 1):
                # Truncate content if too long
                content = (
                    doc.page_content[:500] + "..."
                    if len(doc.page_content) > 500
                    else doc.page_content
                )
                metadata = doc.metadata

                # Format menu item information
                menu_item = f"**Menu Item {i}:**\n"
                menu_item += f"Description: {content}\n"

                # Add metadata if available
                if metadata:
                    if "price" in metadata:
                        menu_item += f"Price: ${metadata['price']}\n"
                    if "category" in metadata:
                        menu_item += f"Category: {metadata['category']}\n"
                    if "availability" in metadata:
                        menu_item += f"Availability: {metadata['availability']}\n"
                    if "ingredients" in metadata:
                        menu_item += f"Ingredients: {metadata['ingredients']}\n"

                results.append(menu_item)

            formatted_result = "\n".join(results)
            logger.info(
                f"Successfully retrieved {len(docs)} menu items for query: '{query}'"
            )

            return (
                f"Here are the menu items I found for '{query}':\n\n{formatted_result}"
            )

        except Exception as e:
            error_msg = f"Error searching menu items: {str(e)}"
            log_error_with_context(e, "menu search")
            logger.error(error_msg)
            return f"I apologize, but I encountered an error while searching our menu. Please try again or contact our staff for assistance."

    async def _arun(self, query: str, k: int = 5) -> str:
        """
        Async version of the menu search.

        Args:
            query: Search query for menu items
            k: Number of items to retrieve

        Returns:
            Formatted string with menu items and details
        """
        return self._run(query, k)

    def search_by_category(self, category: str, k: int = 10) -> str:
        """
        Search menu items by specific category.

        Args:
            category: Menu category (e.g., "appetizers", "main course", "desserts")
            k: Number of items to retrieve

        Returns:
            Formatted string with menu items from the category
        """
        try:
            query = f"category:{category}"
            return self._run(query, k)
        except Exception as e:
            log_error_with_context(e, f"category search for {category}")
            return f"Error searching for {category} items."

    def search_by_price_range(
        self, min_price: float, max_price: float, k: int = 10
    ) -> str:
        """
        Search menu items within a specific price range.

        Args:
            min_price: Minimum price
            max_price: Maximum price
            k: Number of items to retrieve

        Returns:
            Formatted string with menu items in the price range
        """
        try:
            query = f"price between {min_price} and {max_price}"
            return self._run(query, k)
        except Exception as e:
            log_error_with_context(e, f"price range search ${min_price}-${max_price}")
            return (
                f"Error searching for items in price range ${min_price}-${max_price}."
            )

    def get_recommendations(self, preferences: str = "", k: int = 5) -> str:
        """
        Get menu recommendations based on preferences.

        Args:
            preferences: User preferences (e.g., "vegetarian", "spicy", "light")
            k: Number of recommendations

        Returns:
            Formatted string with recommended menu items
        """
        try:
            if preferences:
                query = f"recommended {preferences} popular best"
            else:
                query = "recommended popular best seller favorite"

            return self._run(query, k)
        except Exception as e:
            log_error_with_context(e, f"recommendations for {preferences}")
            return "Error getting menu recommendations."
