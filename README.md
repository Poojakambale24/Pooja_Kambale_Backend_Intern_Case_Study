<div align="center">

![Python](https://img.shields.io/badge/-Python%203.11-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/-Flask-000000?style=for-the-badge&logo=flask&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/-PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/-SQLAlchemy-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white)
![Docker](https://img.shields.io/badge/-Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)

</div>

---

<div align="center">

# StockFlow Inventory Management System

**B2B SaaS Case Study Solution**

</div>

## How to Run

### Prerequisites

- **Python 3.11+** - [Download here](https://www.python.org/downloads/)
- **PostgreSQL 14+** - [Download here](https://www.postgresql.org/download/)
- **Docker** - For database (optional)

### Setup

**1. Clone the Repository**
```bash
git clone https://github.com/Poojakambale24/Pooja_Kambale_Backend_Intern_Case_Study.git
cd Pooja_Kambale_Backend_Intern_Case_Study
```

**2. Start PostgreSQL Database**
```bash
docker run -d --name stockflow-db \
  -e POSTGRES_DB=stockflow \
  -e POSTGRES_USER=admin \
  -e POSTGRES_PASSWORD=admin123 \
  -p 5432:5432 \
  postgres:14-alpine
```

**3. Install Dependencies**
```bash
pip install flask sqlalchemy psycopg2-binary python-dotenv
```

**4. Configure Environment**
```bash
export DATABASE_URL="postgresql://admin:admin123@localhost:5432/stockflow"
export SECRET_KEY="your-secret-key-here"
export FLASK_ENV="development"
```

**5. Initialize Database**
```bash
python -c "from models import Base, engine; Base.metadata.create_all(engine)"
```

**6. Run the Application**
```bash
python api.py
```

**7. Access the API**
- **Base URL**: http://localhost:5000
- **Endpoint**: `GET /api/companies/{company_id}/alerts/low-stock`

---

## How to Test

### Using cURL
```bash
# Get low-stock alerts
curl -X GET "http://localhost:5000/api/companies/1/alerts/low-stock?days_lookback=30" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json"

# Create a product
curl -X POST http://localhost:5000/api/products \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "name": "Widget A",
    "sku": "WID-001",
    "price": 19.99,
    "warehouse_id": 1,
    "initial_quantity": 100
  }'
```

### Using Python
```python
import requests

response = requests.get(
    "http://localhost:5000/api/companies/1/alerts/low-stock",
    headers={"Authorization": "Bearer YOUR_TOKEN"},
    params={"days_lookback": 30}
)
print(response.json())
```

---

## Project Structure

```
solution/
├── CASE_STUDY_SOLUTION.md      # Complete case study documentation
├── models.py                    # SQLAlchemy database models
├── api.py                       # Low-stock alerts API endpoint
├── create_product_corrected.py # Fixed product creation endpoint
└── README.md                    # This file
```

---

## Features Implemented

###  Security
- JWT/token-based authentication
- Multi-tenant data isolation
- Authorization checks (company ownership)
- Input validation and sanitization

###  Data Integrity
- Atomic transactions
- Foreign key constraints
- Unique constraints (SKU, email)
- Check constraints (price validation)

###  Business Logic
- Low-stock threshold alerts
- Sales velocity calculation
- Days-until-stockout prediction
- Preferred supplier selection
- Multi-warehouse support

###  Operational
- Comprehensive logging
- Audit trail (who did what when)
- Error handling with user-friendly messages
- Pagination support
- Background job architecture

---

## API Endpoints

### Low-Stock Alerts
```
GET /api/companies/{company_id}/alerts/low-stock
```

**Query Parameters:**
- `warehouse_id` - Filter by specific warehouse (optional)
- `days_lookback` - Days of sales history (default: 30)
- `min_daily_sales` - Minimum daily sales threshold (default: 0.1)
- `limit` - Maximum results (default: 100)
- `offset` - Pagination offset (default: 0)

**Response:**
```json
{
  "alerts": [
    {
      "product_id": 123,
      "product_name": "Widget A",
      "sku": "WID-001",
      "warehouse_id": 456,
      "warehouse_name": "Main Warehouse",
      "current_stock": 5,
      "threshold": 20,
      "days_until_stockout": 12,
      "supplier": {
        "id": 789,
        "name": "Supplier Corp",
        "contact_email": "orders@supplier.com"
      }
    }
  ],
  "total_alerts": 1
}
```

---

## Database Schema

**15 tables including:**
- Companies, Users, Warehouses
- Products, Categories, Bundles
- Inventory, Transactions, Alerts
- Suppliers, Sales Orders
- Audit Logs

See [CASE_STUDY_SOLUTION.md](CASE_STUDY_SOLUTION.md) for complete SQL schema.

---

## Documentation

### Case Study Solution
Comprehensive documentation covering:
- **Part 1**: Code Review & Debugging (10 issues identified)
- **Part 2**: Database Design (15 tables, ERD)
- **Part 3**: API Implementation (low-stock alerts)

[View Full Documentation →](CASE_STUDY_SOLUTION.md)

---

<div align="center">

**Built with ❤️ using Python, Flask, PostgreSQL, and SQLAlchemy**

</div>
