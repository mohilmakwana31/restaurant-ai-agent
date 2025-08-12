# 🍽️ Restaurant AI Agent

A powerful AI-powered restaurant management system built with Streamlit, featuring menu management, order processing, and intelligent conversation capabilities.

## 🌟 Features

- **💬 AI Chat Assistant**: Natural language interface for menu queries and order processing
- **📊 Analytics Dashboard**: Real-time insights, revenue tracking, and customer analytics  
- **📤 Menu Management**: Upload PDF menus with AI-powered search capabilities
- **📦 Order Processing**: Complete order management with customer tracking
- **🔍 Vector Search**: Semantic menu search using AI embeddings
- **💾 Persistent Memory**: Redis-powered conversation history across sessions

## 🏗️ Architecture

### Core Components
- **Frontend**: Streamlit multi-page application
- **AI/ML**: OpenAI GPT-4 + LangChain agents + Jina embeddings
- **Databases**: PostgreSQL (with pgvector) + Redis
- **Tools**: Menu search, order processing, order history

### Project Structure
```
├── app.py                 # Main Streamlit entry point
├── .env.example          # Environment configuration template
├── pages/                 # Streamlit pages
│   ├── 1_Dashboard.py     # Analytics and metrics
│   ├── 2_Chat_App.py      # AI chat interface
│   └── 3_Upload_Menu.py   # PDF menu upload
├── sample_menu/           # Sample menu files
│   └── Green_Spoon_Menu.pdf # Sample restaurant menu (ready to test!)
├── tools/                 # LangChain agent tools
│   ├── get_menu.py        # Menu search tool
│   └── order/             # Order management tools
├── vector_store/          # Vector database handlers
├── config.py              # Configuration management
├── db_setup.py           # Database initialization
├── logger.py             # Logging configuration
└── sample_data_loader.py # Sample data generator
```

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- Docker (Recommended to reduce setup effort for Redis)
- PostgreSQL database access (Recommend [Neon.com](https://neon.com/) to reduce setup effort)
- OpenAI API key
- Jina AI API key

### Step 1: Clone and Install

```bash
git clone https://github.com/mohilmakwana31/restaurant-ai-agent.git
cd restaurant-ai-agent

# Create and activate virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

**📋 Note**: The project includes a `.env.example` file with all required configuration options and helpful comments.

### Step 2: Database Setup

#### Option A: Using Neon.com (Recommended)
1. Go to [neon.com](https://neon.com/) and create a free account
2. Create a new project
3. Note down your connection details:
   - Host (e.g., `ep-cool-lab-123456.us-east-2.aws.neon.tech`)
   - Database name (usually `neondb`)
   - Username (usually your email or auto-generated)
   - Password (auto-generated)

#### Option B: Local PostgreSQL (Docker)
```bash
# Pull and run PostgreSQL with pgvector extension
docker pull pgvector/pgvector:0.8.0-pg17-bookworm
docker run -d --name postgres-server \
  -e POSTGRES_DB=postgres \
  -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=your_password \
  -p 5432:5432 \
  pgvector/pgvector:0.8.0-pg17-bookworm

# To stop PostgreSQL later
docker stop postgres-server

# To start PostgreSQL again
docker start postgres-server
```

**Note**: Replace `your_password` with a secure password of your choice. Use these credentials in your `.env` file:
```env
PG_HOST=localhost
PG_USER=postgres
PG_PASSWORD=your_password
```

### Step 3: Redis Setup

#### Option A: Local Redis (Docker)
```bash
# Pull and run Redis using Docker
docker pull redis
docker run -d --name redis-server -p 6379:6379 redis

# To stop Redis later
docker stop redis-server

# To start Redis again
docker start redis-server
```

#### Option B: Cloud Redis
Use services like Redis Cloud, Upstash, or AWS ElastiCache and get your Redis URL.

### Step 4: Get API Keys

#### OpenAI API Key
1. Visit [OpenAI API Keys](https://platform.openai.com/api-keys)
2. Create a new secret key
3. Copy the key (starts with `sk-`)

#### Jina AI API Key  
1. Visit [Jina AI](https://jina.ai/)
2. Sign up and go to your dashboard
3. Generate an API key

### Step 5: Environment Configuration

Copy the example environment file and fill in your credentials:

```bash
cp .env.example .env
```

Then edit `.env` with your actual values:

**Required Changes:**
- `OPENAI_API_KEY`: Your OpenAI API key (starts with `sk-`)
- `JINA_API_KEY`: Your Jina AI API key (starts with `jina_`)
- `PG_HOST`: Your database host (e.g., from Neon.com)
- `PG_USER`: Your database username
- `PG_PASSWORD`: Your database password
- `REDIS_URL`: Your Redis connection URL

**Example for Neon.com:**
```env
PG_HOST=ep-cool-lab-123456.us-east-2.aws.neon.tech
PG_USER=neondb_owner
PG_PASSWORD=your_neon_password
```

### Step 6: Initialize Database

Run the database setup script:

```bash
python db_setup.py
```

This will:
- Create `restaurant` and `vector_db` databases
- Install pgvector extension
- Create necessary tables (`master_order`, `orders`)

### Step 7: Load Sample Data (Optional but Recommended)

To populate the database with sample orders for testing:

```bash
python sample_data_loader.py
```

When prompted, enter the number of sample orders (e.g., 50-100).

### Step 8: Run the Application

```bash
streamlit run app.py
```

The application will start at `http://localhost:8501`

## 📱 Using the Application

### 1. Dashboard Page
- View restaurant analytics and metrics
- Monitor order trends and customer insights
- Track revenue and popular menu items

### 2. Chat App Page  
- Interact with the AI assistant
- Ask about menu items: *"What vegetarian options do you have?"*
- Place orders: *"I want to order a Green Garden Salad, my email is john@email.com"*
- Check order history: *"Show me my previous orders"*

### 3. Upload Menu Page
- **🆕 Quick Start**: Use the provided sample menu at `sample_menu/Green_Spoon_Menu.pdf`
- Upload your own PDF menus (must have selectable text)
- Replace existing menu data

## 📄 Sample Menu

The project includes a ready-to-use sample menu:
- **Location**: `sample_menu/Green_Spoon_Menu.pdf`
- **Features**: Complete restaurant menu with appetizers, mains, desserts, and beverages
- **Perfect for**: Testing the AI assistant's menu search and order processing capabilities
- **How to use**: Simply upload this PDF through the "Upload Menu" page to get started immediately

## 🔧 Configuration

### Environment Variables

| Variable | Description | Required | Default |
|----------|-------------|----------|---------|
| `OPENAI_API_KEY` | OpenAI API key | ✅ | - |
| `JINA_API_KEY` | Jina AI API key | ✅ | - |
| `PG_HOST` | PostgreSQL host | ✅ | localhost |
| `PG_USER` | PostgreSQL username | ✅ | postgres |
| `PG_PASSWORD` | PostgreSQL password | ✅ | - |
| `REDIS_URL` | Redis connection URL | ✅ | redis://localhost:6379 |
| `COLLECTION_NAME` | Vector collection name | ❌ | documents |
| `DEBUG` | Debug mode | ❌ | False |

### Database Configuration
The application uses two PostgreSQL databases:
- `restaurant`: For orders and customer data
- `vector_db`: For AI embeddings and menu search

## 🎯 Quick Demo Flow

Want to see the system in action? Follow this recommended flow:

1. **Setup**: Complete steps 1-8 above
2. **Upload Menu**: Go to "Upload Menu" page and upload `sample_menu/Green_Spoon_Menu.pdf`
3. **Load Sample Data**: Run `python sample_data_loader.py` to create order history
4. **Test Chat**: Visit the "Chat App" and try:
   - *"What salads do you have?"*
   - *"I'd like to order a Grilled Chicken Caesar, email: demo@example.com"*
   - *"Show me today's orders"*
5. **View Analytics**: Check the Dashboard for insights and metrics

## 🛠️ Troubleshooting

### Common Issues

#### 1. Database Connection Errors
```bash
# Check your PostgreSQL connection
psql -h your-host -U your-username -d postgres

# For Neon.com, ensure you're using the correct endpoint
```

#### 2. pgvector Extension Missing
```sql
-- Connect to your database and run:
CREATE EXTENSION IF NOT EXISTS vector;
```

#### 3. Redis Connection Issues
```bash
# Test Redis connection
redis-cli ping
# Should return PONG
```

#### 4. PDF Upload Fails
- Ensure PDF has selectable text (not image-only)
- Try the provided sample menu first: `sample_menu/Green_Spoon_Menu.pdf`
- Test by opening the PDF and selecting text with your cursor
- File size limit: 50MB

#### 5. API Key Issues
- Verify OpenAI API key format (starts with `sk-`)
- Check API key permissions and quotas
- Ensure Jina AI key is active

### Logs
Check the `logs/` directory for detailed error information:
- `logs/app.log` - General application logs
- `logs/errors.log` - Error-specific logs  
- `logs/chat.log` - Chat conversation logs

## 🔒 Security Notes

- Keep API keys secure and never commit them to version control
- Use environment variables for all sensitive configuration
- Consider using `.env` for local development
- For production, use proper secret management services


## 🆘 Support

If you encounter issues:
1. Check the troubleshooting section above
2. Review logs in the `logs/` directory
3. Verify all environment variables are set correctly
4. Ensure database connections are working
5. Check API key permissions and quotas

For a quick test, try uploading the sample menu at `sample_menu/Green_Spoon_Menu.pdf` first!

---

**Happy Restaurant Management! 🍽️✨**