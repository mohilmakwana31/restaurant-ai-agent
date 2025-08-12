"""
Order processing and retrieval tools for the restaurant AI agent.
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool
from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Numeric,
    DateTime,
    ForeignKey,
    text,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from sqlalchemy.sql import func
from datetime import datetime
import json

from logger import logger, log_database_operation, log_error_with_context


# SQLAlchemy Models
Base = declarative_base()


class MasterOrder(Base):
    """SQLAlchemy model for master_order table."""

    __tablename__ = "master_order"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), nullable=False)
    total_order_value = Column(Numeric(10, 2), nullable=False)
    created_at = Column(DateTime, default=func.current_timestamp())

    # Relationship to orders
    orders = relationship(
        "Order", back_populates="master_order", cascade="all, delete-orphan"
    )


class Order(Base):
    """SQLAlchemy model for orders table."""

    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(
        Integer, ForeignKey("master_order.id", ondelete="CASCADE"), nullable=False
    )
    order_item = Column(String(255), nullable=False)
    item_price = Column(Numeric(10, 2), nullable=False)
    created_at = Column(DateTime, default=func.current_timestamp())

    # Relationship to master_order
    master_order = relationship("MasterOrder", back_populates="orders")


# Pydantic Models
class OrderItem(BaseModel):
    """Individual order item."""

    item_name: str = Field(description="Name of the menu item")
    price: float = Field(description="Price of the item")


class OrderInput(BaseModel):
    """Input schema for order tool."""

    email: str = Field(description="Customer email address")
    items: List[OrderItem] = Field(description="List of items being ordered")


class GetOrderInput(BaseModel):
    """Input schema for retrieving orders."""

    email: Optional[str] = Field(
        default=None, description="Customer email address (optional)"
    )
    order_id: Optional[int] = Field(
        default=None, description="Specific order ID (optional)"
    )
    limit: int = Field(default=10, description="Maximum number of orders to retrieve")


class OrderTool(BaseTool):
    """
    Custom tool for processing and storing customer orders.
    """

    name: str = "place_order"
    description: str = """
    Use this tool to process and store customer orders. 
    This tool takes customer email and list of items with prices to create an order.
    Use this when customer wants to place an order or confirms their order.
    
    ALWAYS collect the customer's email address before placing an order.
    Input should include 'email' and 'items' (list of objects with 'item_name' and 'price').
    
    Example usage:
    - Customer says: "I want to order a pizza"
    - You ask: "What type of pizza and what's your email?"
    - Customer provides details, then use this tool
    """

    args_schema: type[BaseModel] = OrderInput

    class Config:
        arbitrary_types_allowed = True

    def __init__(self, db_connection_string: str):
        super().__init__()
        object.__setattr__(self, "_db_connection_string", db_connection_string)

        # Create engine and session factory
        engine = create_engine(db_connection_string, echo=False)
        object.__setattr__(self, "_engine", engine)

        # Create tables
        Base.metadata.create_all(engine)

        # Create session factory
        session_factory = sessionmaker(bind=engine)
        object.__setattr__(self, "_SessionLocal", session_factory)

    def _run(self, email: str, items: List[OrderItem]) -> str:
        """Process and store the order."""
        session = self._SessionLocal()
        try:
            logger.info(f"Processing order for email: {email}")
            log_database_operation(
                "INSERT", "master_order", f"Email: {email}, Items: {len(items)}"
            )

            # Calculate total order value
            total_value = sum(float(item.price) for item in items)
            logger.info(f"Total order value: ${total_value}")

            # Create master order
            master_order = MasterOrder(email=email, total_order_value=total_value)
            session.add(master_order)
            session.flush()  # Get the ID

            # Create individual order items
            for item in items:
                order_item = Order(
                    order_id=master_order.id,
                    order_item=item.item_name,
                    item_price=float(item.price),
                )
                session.add(order_item)
                logger.info(f"Added item: {item.item_name} - ${item.price}")

            # Commit the transaction
            session.commit()
            logger.info(f"Order {master_order.id} committed successfully")

            # Format response
            items_list = "\n".join(
                [f"- {item.item_name}: ${item.price:.2f}" for item in items]
            )

            return f"""✅ Order successfully placed!

📧 Customer Email: {email}
🆔 Order ID: {master_order.id}
📋 Items Ordered:
{items_list}
💰 Total Amount: ${total_value:.2f}
📅 Order Time: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

Your order has been confirmed and saved to our system. Thank you for your order!"""

        except Exception as e:
            session.rollback()
            log_error_with_context(e, "order processing", email)
            return f"❌ Error processing order: {str(e)}. Please try again or contact our staff."
        finally:
            session.close()

    async def _arun(self, email: str, items: List[OrderItem]) -> str:
        """Async version of order processing."""
        return self._run(email, items)


class GetOrderTool(BaseTool):
    """
    Tool for retrieving customer orders from the database.
    """

    name: str = "get_orders"
    description: str = """
    Retrieve customer orders from the database.
    Use this tool to:
    - Show a customer their order history
    - Look up specific orders by order ID
    - Check recent orders
    
    If email is available in conversation context, it will filter by that email.
    If no email is provided, it will ask the customer for their email using the LLM.
    """

    args_schema: type[BaseModel] = GetOrderInput

    class Config:
        arbitrary_types_allowed = True

    def __init__(self, db_connection_string: str):
        super().__init__()
        object.__setattr__(self, "_db_connection_string", db_connection_string)

        # Create engine and session factory
        engine = create_engine(db_connection_string, echo=False)
        object.__setattr__(self, "_engine", engine)

        # Create session factory
        session_factory = sessionmaker(bind=engine)
        object.__setattr__(self, "_SessionLocal", session_factory)

    def _run(
        self,
        email: Optional[str] = None,
        order_id: Optional[int] = None,
        limit: int = 10,
    ) -> str:
        """Retrieve orders from database."""
        session = self._SessionLocal()
        try:
            logger.info(
                f"Retrieving orders - Email: {email}, Order ID: {order_id}, Limit: {limit}"
            )
            log_database_operation(
                "SELECT", "master_order", f"Email: {email}, Order ID: {order_id}"
            )

            # Build query
            query = session.query(MasterOrder)

            # Filter by specific order ID if provided
            if order_id:
                query = query.filter(MasterOrder.id == order_id)

            # Filter by email if provided
            if email:
                query = query.filter(MasterOrder.email == email)

            # Order by most recent first and limit results
            orders = query.order_by(MasterOrder.created_at.desc()).limit(limit).all()

            if not orders:
                if email:
                    return f"No orders found for email: {email}"
                elif order_id:
                    return f"No order found with ID: {order_id}"
                else:
                    return "No orders found in the system."

            # Format results
            result_lines = []
            result_lines.append(f"📋 Found {len(orders)} order(s):\n")

            for master_order in orders:
                # Get order items
                order_items = (
                    session.query(Order).filter(Order.order_id == master_order.id).all()
                )

                result_lines.append(f"🆔 Order ID: {master_order.id}")
                result_lines.append(f"📧 Email: {master_order.email}")
                result_lines.append(
                    f"📅 Date: {master_order.created_at.strftime('%Y-%m-%d %H:%M:%S')}"
                )
                result_lines.append(f"💰 Total: ${master_order.total_order_value:.2f}")
                result_lines.append("📋 Items:")

                for item in order_items:
                    result_lines.append(
                        f"   - {item.order_item}: ${item.item_price:.2f}"
                    )

                result_lines.append("")  # Empty line between orders

            return "\n".join(result_lines)

        except Exception as e:
            log_error_with_context(e, "order retrieval")
            return f"❌ Error retrieving orders: {str(e)}"
        finally:
            session.close()

    async def _arun(
        self,
        email: Optional[str] = None,
        order_id: Optional[int] = None,
        limit: int = 10,
    ) -> str:
        """Async version of order retrieval."""
        return self._run(email, order_id, limit)

    def get_recent_orders(self, limit: int = 5) -> str:
        """Get the most recent orders across all customers."""
        return self._run(limit=limit)

    def get_customer_orders(self, email: str, limit: int = 10) -> str:
        """Get all orders for a specific customer."""
        return self._run(email=email, limit=limit)

    def get_order_by_id(self, order_id: int) -> str:
        """Get a specific order by its ID."""
        return self._run(order_id=order_id)

    def get_order_statistics(self) -> str:
        """Get basic order statistics."""
        session = self._SessionLocal()
        try:
            # Get total orders
            total_orders = session.query(MasterOrder).count()

            # Get total revenue
            total_revenue = (
                session.query(func.sum(MasterOrder.total_order_value)).scalar() or 0
            )

            # Get average order value
            avg_order_value = (
                session.query(func.avg(MasterOrder.total_order_value)).scalar() or 0
            )

            # Get orders today
            from datetime import date

            today = date.today()
            orders_today = (
                session.query(MasterOrder)
                .filter(func.date(MasterOrder.created_at) == today)
                .count()
            )

            return f"""📊 Order Statistics:
            
🔢 Total Orders: {total_orders}
💰 Total Revenue: ${total_revenue:.2f}
📈 Average Order Value: ${avg_order_value:.2f}
📅 Orders Today: {orders_today}"""

        except Exception as e:
            log_error_with_context(e, "order statistics")
            return f"❌ Error retrieving order statistics: {str(e)}"
        finally:
            session.close()
