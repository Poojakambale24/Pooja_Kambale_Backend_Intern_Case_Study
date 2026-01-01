from flask import Blueprint, request, jsonify
from sqlalchemy import and_, or_, func, case
from sqlalchemy.orm import joinedload
from datetime import datetime, timedelta
from decimal import Decimal
from functools import wraps
import logging

from models import (
    db, Product, Inventory, Warehouse, ProductSupplier, 
    Supplier, SalesOrder, SalesOrderItem, InventoryAlert, AuditLog
)

logger = logging.getLogger(__name__)

api = Blueprint('api', __name__)



def require_auth(f):
    """
    Authentication decorator - extracts user from JWT token or session.
    In production, implement proper JWT validation or session management.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Example: Extract from JWT token
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({"error": "Authentication required"}), 401
        
        token = auth_header.split(' ')[1]
        
        # Validate token and extract user (implementation depends on auth system)
        user = validate_token_and_get_user(token)
        
        if not user or not user.is_active:
            return jsonify({"error": "Invalid or expired token"}), 401
        
        return f(*args, user=user, **kwargs)
    
    return decorated_function


def validate_token_and_get_user(token):
    """
    Validate JWT token and return user object.
    Placeholder - implement based on your auth system (JWT, OAuth, etc.)
    """
    # Example implementation with PyJWT:
    # try:
    #     payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
    #     user = User.query.get(payload['user_id'])
    #     return user
    # except jwt.ExpiredSignatureError:
    #     return None
    # except jwt.InvalidTokenError:
    #     return None
    
    # For now, return None (replace with actual implementation)
    pass


def get_current_user():
    """Helper to get current user from request context"""
    # Implement based on your authentication system
    pass

@api.route('/api/companies/<int:company_id>/alerts/low-stock', methods=['GET'])
@require_auth
def get_low_stock_alerts(company_id, user):
    """
    Get low-stock alerts for a company across all warehouses.
    
    Query Parameters:
    - warehouse_id: Filter by specific warehouse (optional)
    - days_lookback: Days of sales history to analyze (default: 30, range: 1-365)
    - min_daily_sales: Minimum daily sales to consider "active" (default: 0.1)
    - limit: Maximum number of results (default: 100, max: 1000)
    - offset: Pagination offset (default: 0)
    
    Returns:
    - List of products below threshold with recent sales activity
    - Includes supplier information for reordering
    - Calculates estimated days until stockout
    
    Example:
    GET /api/companies/123/alerts/low-stock?warehouse_id=456&days_lookback=30
    """
    try:
        # 1. Authorization check - ensure user can only access their company
        if user.company_id != company_id:
            logger.warning(
                f"Unauthorized access attempt: user {user.id} tried to access company {company_id}"
            )
            return jsonify({"error": "Access denied"}), 403
        
        # 2. Parse and validate query parameters
        warehouse_id = request.args.get('warehouse_id', type=int)
        days_lookback = request.args.get('days_lookback', default=30, type=int)
        min_daily_sales = request.args.get('min_daily_sales', default=0.1, type=float)
        limit = min(request.args.get('limit', default=100, type=int), 1000)
        offset = request.args.get('offset', default=0, type=int)
        
        # Validate parameter ranges
        if days_lookback < 1 or days_lookback > 365:
            return jsonify({
                "error": "Invalid parameter",
                "details": "days_lookback must be between 1 and 365"
            }), 400
        
        if min_daily_sales < 0:
            return jsonify({
                "error": "Invalid parameter",
                "details": "min_daily_sales must be non-negative"
            }), 400
        
        if offset < 0:
            return jsonify({
                "error": "Invalid parameter",
                "details": "offset must be non-negative"
            }), 400
        
        # 3. Calculate date range for sales analysis
        lookback_date = datetime.utcnow() - timedelta(days=days_lookback)
        
        # 4. Build subquery for average daily sales per product per warehouse
        # This calculates recent sales velocity to predict stockout dates
        sales_subquery = db.session.query(
            SalesOrderItem.product_id,
            SalesOrder.warehouse_id,
            func.coalesce(
                func.sum(SalesOrderItem.quantity) / days_lookback,
                0
            ).label('avg_daily_sales'),
            func.count(SalesOrderItem.id).label('sale_count'),
            func.sum(SalesOrderItem.quantity).label('total_sold')
        ).join(
            SalesOrder,
            SalesOrderItem.order_id == SalesOrder.id
        ).filter(
            SalesOrder.company_id == company_id,
            SalesOrder.order_date >= lookback_date,
            # Only count completed orders, not cancelled
            SalesOrder.status.in_(['confirmed', 'shipped', 'delivered'])
        ).group_by(
            SalesOrderItem.product_id,
            SalesOrder.warehouse_id
        ).subquery('sales')
        
        # 5. Main query: Join inventory with products, suppliers, and sales data
        query = db.session.query(
            Product,
            Inventory,
            Warehouse,
            sales_subquery.c.avg_daily_sales,
            sales_subquery.c.sale_count,
            sales_subquery.c.total_sold,
            ProductSupplier,
            Supplier
        ).join(
            Inventory,
            and_(
                Inventory.product_id == Product.id,
                # Filter for low stock: available quantity below threshold
                # available_quantity is computed as: quantity - reserved_quantity
                Inventory.quantity - Inventory.reserved_quantity < Product.low_stock_threshold
            )
        ).join(
            Warehouse,
            Inventory.warehouse_id == Warehouse.id
        ).outerjoin(
            sales_subquery,
            and_(
                sales_subquery.c.product_id == Product.id,
                sales_subquery.c.warehouse_id == Warehouse.id
            )
        ).outerjoin(
            # Get preferred supplier, or fallback to any active supplier
            ProductSupplier,
            and_(
                ProductSupplier.product_id == Product.id,
                ProductSupplier.is_active == True,
                or_(
                    ProductSupplier.is_preferred == True,
                    # If no preferred supplier, get the first active one
                    ProductSupplier.id == db.session.query(
                        func.min(ProductSupplier.id)
                    ).filter(
                        ProductSupplier.product_id == Product.id,
                        ProductSupplier.is_active == True
                    ).correlate(Product).scalar_subquery()
                )
            )
        ).outerjoin(
            Supplier,
            ProductSupplier.supplier_id == Supplier.id
        ).filter(
            Product.company_id == company_id,
            Product.is_active == True,
            Warehouse.is_active == True,
            # Only alert for products with some stock remaining
            # (completely out of stock is a different alert type)
            Inventory.quantity - Inventory.reserved_quantity > 0
        )
        
        # 6. Apply warehouse filter if specified
        if warehouse_id:
            # Verify warehouse belongs to company
            warehouse_exists = db.session.query(Warehouse).filter(
                Warehouse.id == warehouse_id,
                Warehouse.company_id == company_id
            ).first()
            
            if not warehouse_exists:
                return jsonify({
                    "error": "Warehouse not found",
                    "details": f"Warehouse {warehouse_id} not found or access denied"
                }), 404
            
            query = query.filter(Warehouse.id == warehouse_id)
        
        # 7. Filter for products with recent sales activity
        # Only alert for products that are actually being sold
        # This prevents alerts for obsolete or seasonal products
        query = query.filter(
            or_(
                sales_subquery.c.avg_daily_sales >= min_daily_sales,
                # Include products without sales history (new products)
                sales_subquery.c.avg_daily_sales.is_(None)
            )
        )
        
        # 8. Order by urgency: lowest days-until-stockout first
        # Products selling faster relative to stock are more urgent
        query = query.order_by(
            case(
                (sales_subquery.c.avg_daily_sales > 0,
                 (Inventory.quantity - Inventory.reserved_quantity) / sales_subquery.c.avg_daily_sales),
                else_=999999  # Products without sales go to the end
            ).asc(),
            # Secondary sort: lowest available quantity
            (Inventory.quantity - Inventory.reserved_quantity).asc()
        )
        
        # 9. Apply pagination
        total_count = query.count()
        query = query.limit(limit).offset(offset)
        
        # 10. Execute query
        results = query.all()
        
        # 11. Format response
        alerts = []
        for product, inventory, warehouse, avg_daily_sales, sale_count, total_sold, product_supplier, supplier in results:
            # Calculate available quantity (not reserved for pending orders)
            available_qty = inventory.quantity - inventory.reserved_quantity
            
            # Calculate days until stockout
            if avg_daily_sales and avg_daily_sales > 0:
                days_until_stockout = int(available_qty / avg_daily_sales)
            else:
                # Unknown for products without sales history
                days_until_stockout = None
            
            alert = {
                "product_id": product.id,
                "product_name": product.name,
                "sku": product.sku,
                "category": product.category.name if product.category else None,
                "warehouse_id": warehouse.id,
                "warehouse_name": warehouse.name,
                "warehouse_code": warehouse.code,
                "current_stock": available_qty,
                "reserved_stock": inventory.reserved_quantity,
                "total_stock": inventory.quantity,
                "threshold": product.low_stock_threshold,
                "days_until_stockout": days_until_stockout,
                "avg_daily_sales": round(float(avg_daily_sales), 2) if avg_daily_sales else 0,
                "total_sales_last_period": int(total_sold) if total_sold else 0,
                "sale_count": int(sale_count) if sale_count else 0,
                "reorder_quantity": product.reorder_quantity,
                "unit_price": str(product.selling_price),
                "supplier": None
            }
            
            # Add supplier information if available
            if supplier:
                alert["supplier"] = {
                    "id": supplier.id,
                    "name": supplier.name,
                    "contact_email": supplier.contact_email,
                    "contact_phone": supplier.contact_phone,
                    "lead_time_days": product_supplier.lead_time_days if product_supplier else supplier.lead_time_days,
                    "minimum_order_quantity": product_supplier.minimum_order_quantity if product_supplier else None,
                    "cost_price": str(product_supplier.cost_price) if product_supplier else None,
                    "currency": product_supplier.currency if product_supplier else supplier.currency
                }
            
            alerts.append(alert)
        
        # 12. Log successful request
        logger.info(
            f"Low stock alerts retrieved for company {company_id}",
            extra={
                'company_id': company_id,
                'user_id': user.id,
                'warehouse_id': warehouse_id,
                'alert_count': len(alerts),
                'total_count': total_count
            }
        )
        
        # 13. Return response
        return jsonify({
            "alerts": alerts,
            "total_alerts": len(alerts),
            "total_count": total_count,
            "pagination": {
                "limit": limit,
                "offset": offset,
                "has_more": (offset + len(alerts)) < total_count
            },
            "parameters": {
                "days_lookback": days_lookback,
                "min_daily_sales": min_daily_sales,
                "warehouse_id": warehouse_id
            },
            "generated_at": datetime.utcnow().isoformat() + 'Z'
        }), 200
        
    except Exception as e:
        # Log error with full context
        logger.error(
            f"Error retrieving low stock alerts for company {company_id}: {str(e)}",
            exc_info=True,
            extra={
                'company_id': company_id,
                'user_id': user.id if user else None,
                'warehouse_id': warehouse_id
            }
        )
        
        # Return generic error to client (don't expose internal details)
        return jsonify({
            "error": "Failed to retrieve low stock alerts",
            "message": "An internal error occurred. Please try again later."
        }), 500


# ============================================
# BACKGROUND JOB: CREATE ALERT RECORDS
# ============================================

def create_low_stock_alerts_batch(company_id):
    """
    Background job to populate inventory_alerts table.
    This should run periodically (e.g., hourly via Celery, cron, or AWS Lambda).
    
    Benefits:
    - Pre-computed alerts for fast retrieval
    - Enables push notifications (email/SMS/webhooks)
    - Historical alert tracking (when alert was first triggered)
    - Can track alert resolution
    
    Usage:
    - Schedule as cron job: 0 * * * * python -c "from api import create_low_stock_alerts_batch; create_low_stock_alerts_batch(123)"
    - Or with Celery: @celery.task; create_low_stock_alerts_batch.apply_async((company_id,))
    """
    try:
        logger.info(f"Starting low stock alert batch job for company {company_id}")
        
        # 1. Mark existing low-stock alerts as resolved
        # (products that are no longer low stock)
        db.session.query(InventoryAlert).filter(
            InventoryAlert.status == 'active',
            InventoryAlert.alert_type == 'low_stock',
            # Subquery to find alerts that should be resolved
            InventoryAlert.id.in_(
                db.session.query(InventoryAlert.id).join(
                    Inventory,
                    and_(
                        Inventory.product_id == InventoryAlert.product_id,
                        Inventory.warehouse_id == InventoryAlert.warehouse_id
                    )
                ).join(
                    Product,
                    Inventory.product_id == Product.id
                ).filter(
                    Product.company_id == company_id,
                    # Stock is now above threshold
                    Inventory.quantity - Inventory.reserved_quantity >= Product.low_stock_threshold
                )
            )
        ).update({
            'status': 'resolved',
            'resolved_at': datetime.utcnow()
        }, synchronize_session=False)
        
        # 2. Find products that need new alerts
        # (similar query to the main endpoint, but simpler)
        low_stock_products = db.session.query(
            Product.id,
            Inventory.warehouse_id,
            Inventory.quantity - Inventory.reserved_quantity,
            Product.low_stock_threshold
        ).join(
            Inventory,
            and_(
                Inventory.product_id == Product.id,
                Inventory.quantity - Inventory.reserved_quantity < Product.low_stock_threshold,
                Inventory.quantity - Inventory.reserved_quantity > 0
            )
        ).filter(
            Product.company_id == company_id,
            Product.is_active == True
        ).all()
        
        # 3. Create new alerts for products that don't have active alerts
        new_alerts_created = 0
        for product_id, warehouse_id, current_qty, threshold in low_stock_products:
            # Check if alert already exists
            existing_alert = db.session.query(InventoryAlert).filter(
                InventoryAlert.product_id == product_id,
                InventoryAlert.warehouse_id == warehouse_id,
                InventoryAlert.alert_type == 'low_stock',
                InventoryAlert.status == 'active'
            ).first()
            
            if not existing_alert:
                # Create new alert
                alert = InventoryAlert(
                    product_id=product_id,
                    warehouse_id=warehouse_id,
                    alert_type='low_stock',
                    threshold_value=threshold,
                    current_value=current_qty,
                    status='active'
                )
                db.session.add(alert)
                new_alerts_created += 1
        
        # 4. Commit all changes
        db.session.commit()
        
        logger.info(
            f"Low stock alert batch job completed for company {company_id}",
            extra={
                'company_id': company_id,
                'new_alerts': new_alerts_created
            }
        )
        
        return {
            'success': True,
            'new_alerts_created': new_alerts_created
        }
        
    except Exception as e:
        db.session.rollback()
        logger.error(
            f"Failed to update low stock alerts for company {company_id}: {str(e)}",
            exc_info=True
        )
        return {
            'success': False,
            'error': str(e)
        }


# ============================================
# HELPER: SEND ALERT NOTIFICATIONS
# ============================================

def send_low_stock_notifications(company_id):
    """
    Send email/SMS/webhook notifications for active low-stock alerts.
    Should run after create_low_stock_alerts_batch().
    
    Implementation depends on notification provider:
    - Email: SendGrid, AWS SES, Mailgun
    - SMS: Twilio, AWS SNS
    - Webhook: POST to customer's callback URL
    """
    try:
        # Get active low-stock alerts
        active_alerts = db.session.query(
            InventoryAlert, Product, Warehouse
        ).join(
            Product,
            InventoryAlert.product_id == Product.id
        ).join(
            Warehouse,
            InventoryAlert.warehouse_id == Warehouse.id
        ).filter(
            Product.company_id == company_id,
            InventoryAlert.status == 'active',
            InventoryAlert.alert_type == 'low_stock',
            # Only send if alert is new (created in last hour)
            InventoryAlert.created_at >= datetime.utcnow() - timedelta(hours=1)
        ).all()
        
        if not active_alerts:
            logger.info(f"No new low stock alerts to notify for company {company_id}")
            return
        
        # Group alerts by warehouse for better email formatting
        alerts_by_warehouse = {}
        for alert, product, warehouse in active_alerts:
            if warehouse.id not in alerts_by_warehouse:
                alerts_by_warehouse[warehouse.id] = {
                    'warehouse': warehouse,
                    'alerts': []
                }
            alerts_by_warehouse[warehouse.id]['alerts'].append({
                'product': product,
                'current_stock': alert.current_value,
                'threshold': alert.threshold_value
            })
        
        # Send notifications (implement based on your notification system)
        # Example: send_email(company_id, alerts_by_warehouse)
        # Example: send_webhook(company_id, alerts_by_warehouse)
        
        logger.info(
            f"Sent low stock notifications for company {company_id}",
            extra={
                'company_id': company_id,
                'alert_count': len(active_alerts),
                'warehouses': len(alerts_by_warehouse)
            }
        )
        
    except Exception as e:
        logger.error(
            f"Failed to send low stock notifications: {str(e)}",
            exc_info=True
        )
