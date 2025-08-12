import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
from datetime import datetime
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

from logger import logger, log_database_operation, log_error_with_context
from config import config

# Load environment variables
load_dotenv()

# Page configuration
st.set_page_config(
    page_title="Dashboard - Restaurant AI Agent", page_icon="📊", layout="wide"
)


@st.cache_data(ttl=300)  # Cache for 5 minutes
def get_dashboard_data():
    """Fetch real data from the database for dashboard analytics."""
    try:
        # Create database connection
        orders_db_url = config.get_orders_db_url()
        engine = create_engine(orders_db_url)

        with engine.connect() as conn:
            # 1. Basic metrics
            metrics_query = text("""
                SELECT 
                    COUNT(DISTINCT mo.id) as total_orders,
                    COUNT(DISTINCT mo.email) as unique_customers,
                    SUM(mo.total_order_value) as total_revenue,
                    AVG(mo.total_order_value) as avg_order_value,
                    COUNT(o.id) as total_items_ordered
                FROM master_order mo
                LEFT JOIN orders o ON mo.id = o.order_id
            """)
            metrics_result = conn.execute(metrics_query).fetchone()

            # 2. Daily order trends (last 30 days)
            trends_query = text("""
                SELECT 
                    DATE(created_at) as order_date,
                    COUNT(*) as daily_orders,
                    SUM(total_order_value) as daily_revenue,
                    AVG(total_order_value) as avg_daily_order_value
                FROM master_order 
                WHERE created_at >= CURRENT_DATE - INTERVAL '30 days'
                GROUP BY DATE(created_at)
                ORDER BY order_date
            """)
            trends_df = pd.read_sql(trends_query, conn)

            # 3. Popular menu items
            popular_items_query = text("""
                SELECT 
                    o.order_item,
                    COUNT(*) as order_count,
                    SUM(o.item_price) as total_revenue,
                    AVG(o.item_price) as avg_price,
                    MIN(o.item_price) as min_price,
                    MAX(o.item_price) as max_price
                FROM orders o
                GROUP BY o.order_item
                ORDER BY order_count DESC
                LIMIT 15
            """)
            popular_items_df = pd.read_sql(popular_items_query, conn)

            # 4. Hourly order patterns
            hourly_query = text("""
                SELECT 
                    EXTRACT(HOUR FROM created_at) as hour,
                    COUNT(*) as order_count,
                    AVG(total_order_value) as avg_order_value
                FROM master_order
                GROUP BY EXTRACT(HOUR FROM created_at)
                ORDER BY hour
            """)
            hourly_df = pd.read_sql(hourly_query, conn)

            # 5. Customer analysis
            customer_query = text("""
                SELECT 
                    email,
                    COUNT(*) as order_count,
                    SUM(total_order_value) as total_spent,
                    AVG(total_order_value) as avg_order_value,
                    MIN(created_at) as first_order,
                    MAX(created_at) as last_order
                FROM master_order
                GROUP BY email
                ORDER BY total_spent DESC
                LIMIT 10
            """)
            customers_df = pd.read_sql(customer_query, conn)

            # 6. Recent orders
            recent_orders_query = text("""
                SELECT 
                    mo.id,
                    mo.email,
                    mo.total_order_value,
                    mo.created_at,
                    COUNT(o.id) as items_count
                FROM master_order mo
                LEFT JOIN orders o ON mo.id = o.order_id
                GROUP BY mo.id, mo.email, mo.total_order_value, mo.created_at
                ORDER BY mo.created_at DESC
                LIMIT 20
            """)
            recent_orders_df = pd.read_sql(recent_orders_query, conn)

            # 7. Revenue by time periods
            revenue_periods_query = text("""
                SELECT 
                    'Today' as period,
                    COALESCE(SUM(total_order_value), 0) as revenue,
                    COUNT(*) as orders
                FROM master_order 
                WHERE DATE(created_at) = CURRENT_DATE
                
                UNION ALL
                
                SELECT 
                    'This Week' as period,
                    COALESCE(SUM(total_order_value), 0) as revenue,
                    COUNT(*) as orders
                FROM master_order 
                WHERE created_at >= DATE_TRUNC('week', CURRENT_DATE)
                
                UNION ALL
                
                SELECT 
                    'This Month' as period,
                    COALESCE(SUM(total_order_value), 0) as revenue,
                    COUNT(*) as orders
                FROM master_order 
                WHERE created_at >= DATE_TRUNC('month', CURRENT_DATE)
            """)
            revenue_periods_df = pd.read_sql(revenue_periods_query, conn)

            log_database_operation(
                "SELECT", "dashboard_analytics", "Successfully fetched dashboard data"
            )

            return {
                "metrics": metrics_result,
                "trends": trends_df,
                "popular_items": popular_items_df,
                "hourly": hourly_df,
                "customers": customers_df,
                "recent_orders": recent_orders_df,
                "revenue_periods": revenue_periods_df,
            }

    except Exception as e:
        log_error_with_context(e, "dashboard data fetch")
        logger.error(f"Error fetching dashboard data: {str(e)}")
        return None


def create_summary_cards(data):
    """Create summary metric cards."""
    if not data or not data["metrics"]:
        st.error("Unable to load metrics data")
        return

    metrics = data["metrics"]
    revenue_periods = data["revenue_periods"]

    # Calculate period comparisons
    today_revenue = (
        revenue_periods[revenue_periods["period"] == "Today"]["revenue"].iloc[0]
        if len(revenue_periods) > 0
        else 0
    )
    week_revenue = (
        revenue_periods[revenue_periods["period"] == "This Week"]["revenue"].iloc[0]
        if len(revenue_periods) > 0
        else 0
    )
    today_orders = (
        revenue_periods[revenue_periods["period"] == "Today"]["orders"].iloc[0]
        if len(revenue_periods) > 0
        else 0
    )

    col1, col2, col3, col4, col5 = st.columns(5)

    with col1:
        st.metric(
            label="💰 Total Revenue",
            value=f"${metrics.total_revenue:.2f}" if metrics.total_revenue else "$0.00",
            delta=f"${today_revenue:.2f} today",
        )

    with col2:
        st.metric(
            label="📦 Total Orders",
            value=f"{metrics.total_orders:,}" if metrics.total_orders else "0",
            delta=f"{today_orders} today",
        )

    with col3:
        st.metric(
            label="👥 Unique Customers",
            value=f"{metrics.unique_customers:,}" if metrics.unique_customers else "0",
        )

    with col4:
        st.metric(
            label="📊 Avg Order Value",
            value=f"${metrics.avg_order_value:.2f}"
            if metrics.avg_order_value
            else "$0.00",
        )

    with col5:
        st.metric(
            label="🍽️ Items Ordered",
            value=f"{metrics.total_items_ordered:,}"
            if metrics.total_items_ordered
            else "0",
        )


def create_revenue_trend_chart(trends_df):
    """Create revenue and order trends chart."""
    if trends_df.empty:
        st.info("No trend data available. Start taking orders to see trends!")
        return

    # Create subplot with secondary y-axis
    fig = make_subplots(
        specs=[[{"secondary_y": True}]],
        subplot_titles=("Revenue & Order Trends (Last 30 Days)",),
    )

    # Add revenue line
    fig.add_trace(
        go.Scatter(
            x=trends_df["order_date"],
            y=trends_df["daily_revenue"],
            mode="lines+markers",
            name="Daily Revenue",
            line=dict(color="#FF6B35", width=3),
            marker=dict(size=8),
            hovertemplate="<b>%{x}</b><br>Revenue: $%{y:.2f}<extra></extra>",
        ),
        secondary_y=False,
    )

    # Add orders bar chart
    fig.add_trace(
        go.Bar(
            x=trends_df["order_date"],
            y=trends_df["daily_orders"],
            name="Daily Orders",
            marker_color="#F7931E",
            opacity=0.7,
            hovertemplate="<b>%{x}</b><br>Orders: %{y}<extra></extra>",
        ),
        secondary_y=True,
    )

    # Update layout
    fig.update_layout(
        title=dict(text="Revenue & Order Trends", font_size=20, x=0.5),
        hovermode="x unified",
        showlegend=True,
        height=400,
        margin=dict(l=0, r=0, t=50, b=0),
    )

    fig.update_xaxes(title_text="Date")
    fig.update_yaxes(title_text="Revenue ($)", secondary_y=False)
    fig.update_yaxes(title_text="Number of Orders", secondary_y=True)

    # Add unique key to avoid ID conflicts
    st.plotly_chart(fig, use_container_width=True, key="revenue_trends_chart")


def create_popular_items_chart(popular_items_df):
    """Create popular menu items chart."""
    if popular_items_df.empty:
        st.info("No menu item data available. Orders will show popular items here!")
        return

    # Take top 10 items
    top_items = popular_items_df.head(10)

    fig = go.Figure()

    # Add order count bars
    fig.add_trace(
        go.Bar(
            x=top_items["order_count"],
            y=top_items["order_item"],
            orientation="h",
            name="Order Count",
            marker=dict(
                color=top_items["order_count"],
                colorscale="Oranges",
                colorbar=dict(title="Order Count"),
            ),
            text=top_items["order_count"],
            textposition="outside",
            hovertemplate="<b>%{y}</b><br>Orders: %{x}<br>Revenue: $%{customdata:.2f}<extra></extra>",
            customdata=top_items["total_revenue"],
        )
    )

    fig.update_layout(
        title=dict(text="Most Popular Menu Items", font_size=20, x=0.5),
        xaxis_title="Number of Orders",
        yaxis_title="Menu Items",
        height=400,
        margin=dict(l=0, r=0, t=50, b=0),
        showlegend=False,
    )

    # Add unique key to avoid ID conflicts
    st.plotly_chart(fig, use_container_width=True, key="popular_items_chart")


def create_hourly_pattern_chart(hourly_df):
    """Create hourly order pattern chart."""
    if hourly_df.empty:
        st.info("No hourly pattern data available.")
        return

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=hourly_df["hour"],
            y=hourly_df["order_count"],
            mode="lines+markers",
            name="Orders by Hour",
            line=dict(color="#FF6B35", width=3),
            marker=dict(size=10, color="#F7931E"),
            fill="tonexty",
            fillcolor="rgba(255, 107, 53, 0.1)",
            hovertemplate="<b>Hour: %{x}:00</b><br>Orders: %{y}<br>Avg Value: $%{customdata:.2f}<extra></extra>",
            customdata=hourly_df["avg_order_value"]
            if "avg_order_value" in hourly_df.columns
            else [0] * len(hourly_df),
        )
    )

    fig.update_layout(
        title=dict(text="Order Patterns by Hour", font_size=20, x=0.5),
        xaxis_title="Hour of Day",
        yaxis_title="Number of Orders",
        xaxis=dict(tickmode="linear", tick0=0, dtick=2),
        height=400,
        margin=dict(l=0, r=0, t=50, b=0),
        showlegend=False,
    )

    # Add unique key to avoid ID conflicts
    st.plotly_chart(fig, use_container_width=True, key="hourly_pattern_chart")


def create_customer_analysis_chart(customers_df):
    """Create customer analysis chart."""
    if customers_df.empty:
        st.info("No customer data available.")
        return

    # Take top 8 customers
    top_customers = customers_df.head(8)

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=top_customers["email"],
            y=top_customers["total_spent"],
            name="Total Spent",
            marker=dict(
                color=top_customers["total_spent"],
                colorscale="Viridis",
                colorbar=dict(title="Total Spent ($)"),
            ),
            text=[f"${x:.0f}" for x in top_customers["total_spent"]],
            textposition="outside",
            hovertemplate="<b>%{x}</b><br>Total Spent: $%{y:.2f}<br>Orders: %{customdata}<extra></extra>",
            customdata=top_customers["order_count"],
        )
    )

    fig.update_layout(
        title=dict(text="Top Customers by Revenue", font_size=20, x=0.5),
        xaxis_title="Customer Email",
        yaxis_title="Total Spent ($)",
        height=400,
        margin=dict(l=0, r=0, t=50, b=0),
        showlegend=False,
        xaxis=dict(tickangle=45),
    )

    # Add unique key to avoid ID conflicts
    st.plotly_chart(fig, use_container_width=True, key="customer_analysis_chart")


def display_recent_orders_table(recent_orders_df):
    """Display recent orders in a formatted table."""
    if recent_orders_df.empty:
        st.info("No recent orders to display.")
        return

    # Format the data for display
    display_df = recent_orders_df.copy()
    display_df["total_order_value"] = display_df["total_order_value"].apply(
        lambda x: f"${x:.2f}"
    )
    display_df["created_at"] = pd.to_datetime(display_df["created_at"]).dt.strftime(
        "%Y-%m-%d %H:%M"
    )

    # Rename columns for better display
    display_df = display_df.rename(
        columns={
            "id": "Order ID",
            "email": "Customer Email",
            "total_order_value": "Order Value",
            "created_at": "Order Time",
            "items_count": "Items Count",
        }
    )

    st.dataframe(display_df, use_container_width=True, hide_index=True)


def display_analytics_tables(dashboard_data):
    """Display detailed analytics tables."""
    if not dashboard_data:
        st.error("No data available for analytics tables.")
        return

    # Single set of tabs - removed duplicate
    tab1, tab2, tab3 = st.tabs(
        ["🍽️ Menu Performance", "👥 Customer Insights", "📊 Revenue Analysis"]
    )

    with tab1:
        st.markdown("#### Menu Item Performance")
        if (
            dashboard_data["popular_items"] is not None
            and not dashboard_data["popular_items"].empty
        ):
            menu_df = dashboard_data["popular_items"].copy()
            menu_df["total_revenue"] = menu_df["total_revenue"].apply(
                lambda x: f"${x:.2f}"
            )
            menu_df["avg_price"] = menu_df["avg_price"].apply(lambda x: f"${x:.2f}")
            menu_df["min_price"] = menu_df["min_price"].apply(lambda x: f"${x:.2f}")
            menu_df["max_price"] = menu_df["max_price"].apply(lambda x: f"${x:.2f}")

            menu_df = menu_df.rename(
                columns={
                    "order_item": "Menu Item",
                    "order_count": "Orders",
                    "total_revenue": "Total Revenue",
                    "avg_price": "Avg Price",
                    "min_price": "Min Price",
                    "max_price": "Max Price",
                }
            )

            st.dataframe(menu_df, use_container_width=True, hide_index=True)

            # Additional insights
            if len(dashboard_data["popular_items"]) > 0:
                st.markdown("##### 📊 Menu Insights")
                col1, col2, col3 = st.columns(3)

                with col1:
                    top_item = dashboard_data["popular_items"].iloc[0]["order_item"]
                    top_orders = dashboard_data["popular_items"].iloc[0]["order_count"]
                    st.metric("🥇 Most Popular Item", top_item, f"{top_orders} orders")

                with col2:
                    highest_revenue_idx = dashboard_data["popular_items"][
                        "total_revenue"
                    ].idxmax()
                    highest_revenue_item = dashboard_data["popular_items"].loc[
                        highest_revenue_idx, "order_item"
                    ]
                    highest_revenue = dashboard_data["popular_items"][
                        "total_revenue"
                    ].max()
                    st.metric(
                        "💰 Highest Revenue Item",
                        highest_revenue_item,
                        f"${highest_revenue:.2f}",
                    )

                with col3:
                    avg_item_price = dashboard_data["popular_items"]["avg_price"].mean()
                    st.metric("📊 Average Item Price", f"${avg_item_price:.2f}")
        else:
            st.info(
                "📝 No menu performance data available. Start taking orders to see menu analytics!"
            )

    with tab2:
        st.markdown("#### Top Customers")
        if (
            dashboard_data["customers"] is not None
            and not dashboard_data["customers"].empty
        ):
            customers_display = dashboard_data["customers"].copy()
            customers_display["total_spent"] = customers_display["total_spent"].apply(
                lambda x: f"${x:.2f}"
            )
            customers_display["avg_order_value"] = customers_display[
                "avg_order_value"
            ].apply(lambda x: f"${x:.2f}")
            customers_display["first_order"] = pd.to_datetime(
                customers_display["first_order"]
            ).dt.strftime("%Y-%m-%d")
            customers_display["last_order"] = pd.to_datetime(
                customers_display["last_order"]
            ).dt.strftime("%Y-%m-%d")

            customers_display = customers_display.rename(
                columns={
                    "email": "Customer Email",
                    "order_count": "Total Orders",
                    "total_spent": "Total Spent",
                    "avg_order_value": "Avg Order Value",
                    "first_order": "First Order",
                    "last_order": "Last Order",
                }
            )

            st.dataframe(customers_display, use_container_width=True, hide_index=True)

            # Customer insights
            st.markdown("##### 📈 Customer Insights")
            col1, col2, col3, col4 = st.columns(4)

            with col1:
                total_customers = len(dashboard_data["customers"])
                st.metric("👥 Total Customers", total_customers)

            with col2:
                avg_lifetime_value = dashboard_data["customers"]["total_spent"].mean()
                st.metric("💎 Avg Customer LTV", f"${avg_lifetime_value:.2f}")

            with col3:
                repeat_customers = len(
                    dashboard_data["customers"][
                        dashboard_data["customers"]["order_count"] > 1
                    ]
                )
                repeat_rate = (
                    (repeat_customers / total_customers * 100)
                    if total_customers > 0
                    else 0
                )
                st.metric("🔄 Repeat Customer Rate", f"{repeat_rate:.1f}%")

            with col4:
                avg_orders_per_customer = dashboard_data["customers"][
                    "order_count"
                ].mean()
                st.metric("📦 Avg Orders/Customer", f"{avg_orders_per_customer:.1f}")
        else:
            st.info(
                "👥 No customer data available. Orders will populate customer analytics!"
            )

    with tab3:
        st.markdown("#### Revenue by Period")
        if (
            dashboard_data["revenue_periods"] is not None
            and not dashboard_data["revenue_periods"].empty
        ):
            revenue_display = dashboard_data["revenue_periods"].copy()
            revenue_display["revenue"] = revenue_display["revenue"].apply(
                lambda x: f"${x:.2f}"
            )

            revenue_display = revenue_display.rename(
                columns={
                    "period": "Time Period",
                    "revenue": "Revenue",
                    "orders": "Orders",
                }
            )

            st.dataframe(revenue_display, use_container_width=True, hide_index=True)
        else:
            st.info("No revenue period data available.")


def main():
    """Main dashboard function."""

    logger.info("Loading dashboard page")

    # Header
    st.title("📊 Restaurant Analytics Dashboard")
    st.markdown("Real-time insights and analytics for your restaurant operations")

    # Load real data from database
    with st.spinner("Loading dashboard data..."):
        data = get_dashboard_data()

    if not data:
        st.error(
            "⚠️ Unable to connect to database or fetch data. Please check your configuration."
        )
        st.info(
            "Make sure your PostgreSQL database is running and the connection settings are correct."
        )
        return

    # Summary Cards
    st.subheader("🎯 Key Performance Indicators")
    create_summary_cards(data)

    st.markdown("---")

    # Main Charts Row 1
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("📈 Revenue & Order Trends")
        create_revenue_trend_chart(data["trends"])

    with col2:
        st.subheader("🍽️ Most Popular Items")
        create_popular_items_chart(data["popular_items"])

    # Main Charts Row 2
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("🕐 Hourly Order Patterns")
        create_hourly_pattern_chart(data["hourly"])

    with col2:
        st.subheader("👥 Top Customers")
        create_customer_analysis_chart(data["customers"])

    # Recent Orders Section
    st.markdown("---")
    st.subheader("📋 Recent Orders")
    display_recent_orders_table(data["recent_orders"])

    # Detailed Analytics Tables
    st.markdown("---")
    st.subheader("📊 Detailed Analytics")
    display_analytics_tables(data)

    # Quick Actions
    st.markdown("---")
    st.subheader("🚀 Quick Actions")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        if st.button(
            "📤 Upload New Menu", use_container_width=True, key="upload_menu_btn"
        ):
            st.switch_page("pages/3_Upload_Menu.py")

    with col2:
        if st.button(
            "💬 Open Chat Interface", use_container_width=True, key="open_chat_btn"
        ):
            st.switch_page("pages/2_Chat_App.py")

    with col3:
        if st.button(
            "🔄 Refresh All Data", use_container_width=True, key="refresh_data_btn"
        ):
            st.cache_data.clear()
            st.rerun()

    with col4:
        if st.button(
            "📊 Export Analytics", use_container_width=True, key="export_analytics_btn"
        ):
            # This could be implemented to export data as CSV/Excel
            st.info("Export functionality coming soon!")

    # Footer with refresh info
    st.markdown("---")
    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown(
            f"📅 **Last Updated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )

    with col2:
        pass

    with col3:
        total_orders = data["metrics"].total_orders if data["metrics"] else 0
        st.markdown(f"📊 **Data Source**: {total_orders} orders in database")


if __name__ == "__main__":
    main()
