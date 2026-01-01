from flask import Flask, request, jsonify
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from decimal import Decimal, InvalidOperation
import logging
from functools import wraps

from models import db, Product, Inventory, Warehouse, AuditLog, User

app = Flask(__name__)
logger = logging.getLogger(__name__)


def require_auth(f):
    """
    Decorator for authentication/authorization.
    Extracts user from JWT token or session.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Extract user/company from token or session
        user = get_current_user()  # Implement based on auth system
        if not user:
            return jsonify({"error": "Authentication required"}), 401
        return f(*args, user=user, **kwargs)
    return decorated_function


def get_current_user():
    """
    Extract current user from request context.
    Implement based on your authentication system (JWT, OAuth, sessions).
    """
    # Placeholder - replace with actual implementation
    pass


@app.route('/api/products', methods=['POST'])
@require_auth
def create_product(user):
    """
    Create a new product with initial inventory.
    
    Required fields: name, sku, price, warehouse_id, initial_quantity
    Optional fields: description, category, low_stock_threshold
    
    Returns:
        201: Product created successfully with full product details
        400: Validation error (missing fields, invalid data types)
        404: Warehouse not found or access denied
        409: SKU already exists (duplicate)
        500: Internal server error (database failure)
    """
    try:
        # 1. Validate request has JSON body
        data = request.get_json()
        if not data:
            return jsonify({
                "error": "Invalid request",
                "details": "Request body must be JSON"
            }), 400
        
        # 2. Validate input data
        validation_errors = validate_product_data(data)
        if validation_errors:
            return jsonify({
                "error": "Validation failed",
                "details": validation_errors
            }), 400
        
        # 3. Parse and validate price as Decimal (avoid floating-point errors)
        try:
            price = Decimal(str(data['price']))
            if price < 0:
                return jsonify({"error": "Price must be non-negative"}), 400
        except (InvalidOperation, ValueError):
            return jsonify({"error": "Invalid price format"}), 400
        
        # 4. Verify warehouse exists and belongs to user's company (SECURITY)
        warehouse = Warehouse.query.filter_by(
            id=data['warehouse_id'],
            company_id=user.company_id
        ).first()
        
        if not warehouse:
            return jsonify({
                "error": "Warehouse not found or access denied"
            }), 404
        
        # 5. Check SKU uniqueness within company (BUSINESS RULE)
        existing_product = Product.query.filter_by(
            sku=data['sku'].strip().upper(),
            company_id=user.company_id
        ).first()
        
        if existing_product:
            return jsonify({
                "error": "SKU already exists",
                "existing_product_id": existing_product.id,
                "message": "Each product must have a unique SKU"
            }), 409
        
        # 6. Use database transaction for atomic operation (CRITICAL FIX)
        try:
            # Create product
            product = Product(
                name=data['name'].strip(),
                sku=data['sku'].strip().upper(),
                price=price,
                company_id=user.company_id,
                description=data.get('description', '').strip(),
                category=data.get('category'),
                low_stock_threshold=data.get('low_stock_threshold', 10),
                created_by=user.id
            )
            
            db.session.add(product)
            db.session.flush()  # Get product.id without committing yet
            
            # Create initial inventory record
            initial_quantity = int(data.get('initial_quantity', 0))
            if initial_quantity < 0:
                raise ValueError("Initial quantity cannot be negative")
            
            inventory = Inventory(
                product_id=product.id,
                warehouse_id=data['warehouse_id'],
                quantity=initial_quantity,
                created_by=user.id
            )
            
            db.session.add(inventory)
            
            # Create audit log entry (COMPLIANCE)
            audit_log = AuditLog(
                entity_type='product',
                entity_id=product.id,
                action='create',
                user_id=user.id,
                company_id=user.company_id,
                details={
                    'sku': product.sku,
                    'warehouse_id': warehouse.id,
                    'initial_quantity': initial_quantity
                }
            )
            db.session.add(audit_log)
            
            # Commit all changes atomically (ALL OR NOTHING)
            db.session.commit()
            
            # 7. Log successful operation
            logger.info(
                f"Product created: {product.id} by user {user.id}",
                extra={
                    'product_id': product.id,
                    'sku': product.sku,
                    'user_id': user.id,
                    'company_id': user.company_id
                }
            )
            
            # 8. Return complete product information (BETTER API DESIGN)
            return jsonify({
                "message": "Product created successfully",
                "product": {
                    "id": product.id,
                    "name": product.name,
                    "sku": product.sku,
                    "price": str(product.price),
                    "description": product.description,
                    "category": product.category,
                    "low_stock_threshold": product.low_stock_threshold,
                    "warehouse": {
                        "id": warehouse.id,
                        "name": warehouse.name
                    },
                    "initial_quantity": initial_quantity,
                    "created_at": product.created_at.isoformat()
                }
            }), 201
            
        except IntegrityError as e:
            db.session.rollback()
            logger.error(f"Database integrity error: {str(e)}")
            
            # Parse error to provide user-friendly message
            if 'unique constraint' in str(e).lower():
                return jsonify({
                    "error": "Duplicate entry",
                    "details": "A product with this SKU or reference already exists"
                }), 409
            elif 'foreign key' in str(e).lower():
                return jsonify({
                    "error": "Invalid reference",
                    "details": "Referenced warehouse or category does not exist"
                }), 400
            else:
                return jsonify({
                    "error": "Database constraint violation",
                    "details": "Please check your input and try again"
                }), 409
            
        except ValueError as e:
            db.session.rollback()
            return jsonify({
                "error": "Validation error",
                "details": str(e)
            }), 400
            
    except SQLAlchemyError as e:
        db.session.rollback()
        logger.error(f"Database error in create_product: {str(e)}", exc_info=True)
        return jsonify({
            "error": "Database operation failed",
            "message": "Please try again later"
        }), 500
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Unexpected error in create_product: {str(e)}", exc_info=True)
        return jsonify({
            "error": "Internal server error"
        }), 500


# ============================================
# VALIDATION HELPER
# ============================================

def validate_product_data(data):
    """
    Validate required fields and data types.
    Returns list of error messages (empty if valid).
    """
    errors = []
    
    # Check required fields
    required_fields = ['name', 'sku', 'price', 'warehouse_id']
    for field in required_fields:
        if field not in data:
            errors.append(f"Missing required field: {field}")
        elif isinstance(data[field], str) and not data[field].strip():
            errors.append(f"Field cannot be empty: {field}")
    
    # Validate data types
    if 'warehouse_id' in data:
        try:
            int(data['warehouse_id'])
        except (ValueError, TypeError):
            errors.append("warehouse_id must be an integer")
    
    if 'initial_quantity' in data:
        try:
            qty = int(data['initial_quantity'])
            if qty < 0:
                errors.append("initial_quantity cannot be negative")
        except (ValueError, TypeError):
            errors.append("initial_quantity must be an integer")
    
    if 'low_stock_threshold' in data:
        try:
            threshold = int(data['low_stock_threshold'])
            if threshold < 0:
                errors.append("low_stock_threshold cannot be negative")
        except (ValueError, TypeError):
            errors.append("low_stock_threshold must be an integer")
    
    # Validate SKU format (alphanumeric and hyphens/underscores only)
    if 'sku' in data:
        sku = str(data['sku']).strip()
        if len(sku) < 3 or len(sku) > 50:
            errors.append("SKU must be between 3 and 50 characters")
        if not all(c.isalnum() or c in '-_' for c in sku):
            errors.append("SKU can only contain letters, numbers, hyphens, and underscores")
    
    # Validate name length
    if 'name' in data:
        name = str(data['name']).strip()
        if len(name) < 1 or len(name) > 255:
            errors.append("Product name must be between 1 and 255 characters")
    
    return errors


"""
ORIGINAL CODE PROBLEMS:
1.  No input validation
2.  No error handling
3.  Two separate commits (race condition)
4.  No SKU uniqueness check
5.  No authentication/authorization
6.  No warehouse validation
7.  No logging/audit trail
8.  Floating-point price handling
9.  Minimal response data
10. No idempotency

CORRECTED CODE IMPROVEMENTS:
1.  Comprehensive input validation
2.  Try-catch blocks with specific error handling
3.  Single transaction with flush() then commit()
4.  SKU uniqueness enforced
5.  @require_auth decorator
6.  Warehouse existence and ownership check
7.  Audit logging and structured logging
8.  Decimal type for precise currency handling
9.  Complete product data in response
10. Proper HTTP status codes (201, 400, 404, 409, 500)

SECURITY IMPROVEMENTS:
- Multi-tenant isolation (company_id check)
- SQL injection prevention (ORM usage)
- Input sanitization (strip(), validation)
- Authorization checks (warehouse ownership)

DATA INTEGRITY IMPROVEMENTS:
- Atomic transactions (all-or-nothing)
- Foreign key validation
- Unique constraint enforcement
- Type safety (Decimal, int conversions)

OPERATIONAL IMPROVEMENTS:
- Structured logging for debugging
- Audit trail for compliance
- User-friendly error messages
- Detailed error context for debugging
"""


if __name__ == '__main__':
    app.run(debug=True)
