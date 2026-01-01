from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Boolean, DECIMAL, Text, 
    ForeignKey, DateTime, CheckConstraint, UniqueConstraint, Index
)
from sqlalchemy.orm import relationship, declarative_base
from sqlalchemy.dialects.postgresql import JSONB, INET

Base = declarative_base()


class Company(Base):
    __tablename__ = 'companies'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    slug = Column(String(100), unique=True, nullable=False)
    billing_email = Column(String(255), nullable=False)
    subscription_tier = Column(String(50), nullable=False, default='free')
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    users = relationship("User", back_populates="company")
    warehouses = relationship("Warehouse", back_populates="company")
    products = relationship("Product", back_populates="company")
    suppliers = relationship("Supplier", back_populates="company")
    
    __table_args__ = (
        CheckConstraint(
            "subscription_tier IN ('free', 'starter', 'professional', 'enterprise')",
            name='valid_subscription_tier'
        ),
    )


class User(Base):
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id', ondelete='CASCADE'), nullable=False)
    email = Column(String(255), nullable=False)
    password_hash = Column(String(255), nullable=False)
    first_name = Column(String(100))
    last_name = Column(String(100))
    role = Column(String(50), nullable=False, default='user')
    is_active = Column(Boolean, default=True)
    last_login_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    company = relationship("Company", back_populates="users")
    
    __table_args__ = (
        UniqueConstraint('company_id', 'email', name='unique_email_per_company'),
        CheckConstraint(
            "role IN ('admin', 'manager', 'user', 'viewer')",
            name='valid_role'
        ),
    )


class Warehouse(Base):
    __tablename__ = 'warehouses'
    
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id', ondelete='CASCADE'), nullable=False)
    name = Column(String(255), nullable=False)
    code = Column(String(50), nullable=False)
    address_line1 = Column(String(255))
    address_line2 = Column(String(255))
    city = Column(String(100))
    state = Column(String(100))
    postal_code = Column(String(20))
    country = Column(String(2), nullable=False)
    is_active = Column(Boolean, default=True)
    warehouse_type = Column(String(50), default='standard')
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    company = relationship("Company", back_populates="warehouses")
    inventory = relationship("Inventory", back_populates="warehouse")
    
    __table_args__ = (
        UniqueConstraint('company_id', 'code', name='unique_warehouse_code'),
        CheckConstraint(
            "warehouse_type IN ('standard', 'cold_storage', 'hazmat', 'fulfillment_center')",
            name='valid_warehouse_type'
        ),
    )


class Supplier(Base):
    __tablename__ = 'suppliers'
    
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id', ondelete='CASCADE'), nullable=False)
    name = Column(String(255), nullable=False)
    contact_name = Column(String(255))
    contact_email = Column(String(255))
    contact_phone = Column(String(50))
    address_line1 = Column(String(255))
    address_line2 = Column(String(255))
    city = Column(String(100))
    state = Column(String(100))
    postal_code = Column(String(20))
    country = Column(String(2))
    payment_terms = Column(String(100))
    lead_time_days = Column(Integer, default=7)
    minimum_order_value = Column(DECIMAL(15, 2))
    currency = Column(String(3), default='USD')
    is_active = Column(Boolean, default=True)
    rating = Column(DECIMAL(2, 1))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    company = relationship("Company", back_populates="suppliers")
    product_suppliers = relationship("ProductSupplier", back_populates="supplier")
    
    __table_args__ = (
        CheckConstraint('rating >= 0 AND rating <= 5', name='valid_rating'),
    )


class ProductCategory(Base):
    __tablename__ = 'product_categories'
    
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id', ondelete='CASCADE'), nullable=False)
    name = Column(String(255), nullable=False)
    parent_category_id = Column(Integer, ForeignKey('product_categories.id', ondelete='SET NULL'))
    description = Column(Text)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    
    # Relationships
    products = relationship("Product", back_populates="category")
    
    __table_args__ = (
        UniqueConstraint('company_id', 'name', 'parent_category_id', name='unique_category_name'),
    )


class Product(Base):
    __tablename__ = 'products'
    
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id', ondelete='CASCADE'), nullable=False)
    category_id = Column(Integer, ForeignKey('product_categories.id', ondelete='SET NULL'))
    name = Column(String(255), nullable=False)
    sku = Column(String(100), nullable=False)
    description = Column(Text)
    cost_price = Column(DECIMAL(15, 2))
    selling_price = Column(DECIMAL(15, 2), nullable=False)
    currency = Column(String(3), default='USD')
    unit_of_measure = Column(String(20), default='unit')
    weight = Column(DECIMAL(10, 3))
    dimensions_length = Column(DECIMAL(10, 2))
    dimensions_width = Column(DECIMAL(10, 2))
    dimensions_height = Column(DECIMAL(10, 2))
    low_stock_threshold = Column(Integer, default=10)
    reorder_quantity = Column(Integer, default=100)
    is_bundle = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    barcode = Column(String(100))
    image_url = Column(String(500))
    created_by = Column(Integer, ForeignKey('users.id', ondelete='SET NULL'))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    company = relationship("Company", back_populates="products")
    category = relationship("ProductCategory", back_populates="products")
    inventory = relationship("Inventory", back_populates="product")
    product_suppliers = relationship("ProductSupplier", back_populates="product")
    bundle_items = relationship(
        "ProductBundleItem", 
        foreign_keys="ProductBundleItem.bundle_product_id",
        back_populates="bundle_product"
    )
    
    __table_args__ = (
        UniqueConstraint('company_id', 'sku', name='unique_sku'),
        CheckConstraint('selling_price >= 0', name='positive_price'),
        CheckConstraint('cost_price IS NULL OR cost_price >= 0', name='valid_cost_price'),
    )


class ProductBundleItem(Base):
    __tablename__ = 'product_bundle_items'
    
    id = Column(Integer, primary_key=True)
    bundle_product_id = Column(Integer, ForeignKey('products.id', ondelete='CASCADE'), nullable=False)
    component_product_id = Column(Integer, ForeignKey('products.id', ondelete='CASCADE'), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    
    # Relationships
    bundle_product = relationship(
        "Product", 
        foreign_keys=[bundle_product_id],
        back_populates="bundle_items"
    )
    component_product = relationship("Product", foreign_keys=[component_product_id])
    
    __table_args__ = (
        CheckConstraint('quantity > 0', name='valid_quantity'),
        CheckConstraint('bundle_product_id != component_product_id', name='no_self_reference'),
        UniqueConstraint('bundle_product_id', 'component_product_id', name='unique_bundle_component'),
    )


class ProductSupplier(Base):
    __tablename__ = 'product_suppliers'
    
    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey('products.id', ondelete='CASCADE'), nullable=False)
    supplier_id = Column(Integer, ForeignKey('suppliers.id', ondelete='CASCADE'), nullable=False)
    supplier_sku = Column(String(100))
    cost_price = Column(DECIMAL(15, 2), nullable=False)
    currency = Column(String(3), default='USD')
    lead_time_days = Column(Integer, default=7)
    minimum_order_quantity = Column(Integer, default=1)
    is_preferred = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    last_purchase_date = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    product = relationship("Product", back_populates="product_suppliers")
    supplier = relationship("Supplier", back_populates="product_suppliers")
    
    __table_args__ = (
        UniqueConstraint('product_id', 'supplier_id', name='unique_product_supplier'),
    )


class Inventory(Base):
    __tablename__ = 'inventory'
    
    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey('products.id', ondelete='CASCADE'), nullable=False)
    warehouse_id = Column(Integer, ForeignKey('warehouses.id', ondelete='CASCADE'), nullable=False)
    quantity = Column(Integer, nullable=False, default=0)
    reserved_quantity = Column(Integer, nullable=False, default=0)
    # available_quantity is a computed column in database: quantity - reserved_quantity
    last_counted_at = Column(DateTime(timezone=True))
    last_counted_by = Column(Integer, ForeignKey('users.id', ondelete='SET NULL'))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    product = relationship("Product", back_populates="inventory")
    warehouse = relationship("Warehouse", back_populates="inventory")
    
    __table_args__ = (
        UniqueConstraint('product_id', 'warehouse_id', name='unique_product_warehouse'),
        CheckConstraint('quantity >= 0', name='valid_quantity'),
        CheckConstraint('reserved_quantity >= 0', name='valid_reserved'),
        CheckConstraint('reserved_quantity <= quantity', name='reserved_not_exceed_quantity'),
    )


class InventoryTransaction(Base):
    __tablename__ = 'inventory_transactions'
    
    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey('products.id', ondelete='CASCADE'), nullable=False)
    warehouse_id = Column(Integer, ForeignKey('warehouses.id', ondelete='CASCADE'), nullable=False)
    transaction_type = Column(String(50), nullable=False)
    quantity_change = Column(Integer, nullable=False)
    quantity_before = Column(Integer, nullable=False)
    quantity_after = Column(Integer, nullable=False)
    reference_type = Column(String(50))
    reference_id = Column(Integer)
    notes = Column(Text)
    created_by = Column(Integer, ForeignKey('users.id', ondelete='SET NULL'))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    
    __table_args__ = (
        CheckConstraint(
            "transaction_type IN ('stock_in', 'stock_out', 'adjustment', 'transfer_in', "
            "'transfer_out', 'return', 'damage', 'theft', 'count_adjustment')",
            name='valid_transaction_type'
        ),
        Index('idx_inv_trans_product', 'product_id'),
        Index('idx_inv_trans_warehouse', 'warehouse_id'),
        Index('idx_inv_trans_created_at', 'created_at'),
        Index('idx_inv_trans_reference', 'reference_type', 'reference_id'),
    )


class InventoryAlert(Base):
    __tablename__ = 'inventory_alerts'
    
    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey('products.id', ondelete='CASCADE'), nullable=False)
    warehouse_id = Column(Integer, ForeignKey('warehouses.id', ondelete='CASCADE'), nullable=False)
    alert_type = Column(String(50), nullable=False)
    threshold_value = Column(Integer)
    current_value = Column(Integer)
    status = Column(String(20), default='active')
    resolved_at = Column(DateTime(timezone=True))
    resolved_by = Column(Integer, ForeignKey('users.id', ondelete='SET NULL'))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    
    __table_args__ = (
        CheckConstraint(
            "alert_type IN ('low_stock', 'out_of_stock', 'overstock', 'approaching_expiry')",
            name='valid_alert_type'
        ),
        CheckConstraint("status IN ('active', 'resolved', 'dismissed')", name='valid_status'),
    )


class SalesOrder(Base):
    __tablename__ = 'sales_orders'
    
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id', ondelete='CASCADE'), nullable=False)
    order_number = Column(String(100), nullable=False)
    warehouse_id = Column(Integer, ForeignKey('warehouses.id', ondelete='SET NULL'))
    customer_name = Column(String(255))
    customer_email = Column(String(255))
    order_date = Column(DateTime(timezone=True), default=datetime.utcnow)
    status = Column(String(50), default='pending')
    total_amount = Column(DECIMAL(15, 2))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    
    # Relationships
    items = relationship("SalesOrderItem", back_populates="order")
    
    __table_args__ = (
        UniqueConstraint('company_id', 'order_number', name='unique_order_number'),
        CheckConstraint(
            "status IN ('pending', 'confirmed', 'shipped', 'delivered', 'cancelled')",
            name='valid_order_status'
        ),
    )


class SalesOrderItem(Base):
    __tablename__ = 'sales_order_items'
    
    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey('sales_orders.id', ondelete='CASCADE'), nullable=False)
    product_id = Column(Integer, ForeignKey('products.id', ondelete='CASCADE'), nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(DECIMAL(15, 2), nullable=False)
    total_price = Column(DECIMAL(15, 2), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    
    # Relationships
    order = relationship("SalesOrder", back_populates="items")
    
    __table_args__ = (
        CheckConstraint('quantity > 0', name='valid_quantity'),
        CheckConstraint('unit_price >= 0', name='valid_unit_price'),
    )


class AuditLog(Base):
    __tablename__ = 'audit_logs'
    
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id', ondelete='CASCADE'))
    user_id = Column(Integer, ForeignKey('users.id', ondelete='SET NULL'))
    entity_type = Column(String(50), nullable=False)
    entity_id = Column(Integer)
    action = Column(String(50), nullable=False)
    changes = Column(JSONB)
    ip_address = Column(INET)
    user_agent = Column(Text)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    
    __table_args__ = (
        CheckConstraint(
            "action IN ('create', 'update', 'delete', 'view', 'export')",
            name='valid_action'
        ),
        Index('idx_audit_logs_company', 'company_id'),
        Index('idx_audit_logs_user', 'user_id'),
        Index('idx_audit_logs_entity', 'entity_type', 'entity_id'),
        Index('idx_audit_logs_created_at', 'created_at'),
    )
