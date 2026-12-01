
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session,joinedload
from sqlalchemy.exc import IntegrityError

import json
from app.database.connection import get_db
from app.models.products import Product
from app.schemas.product import ProductCreate, ProductUpdate,ProductResponse,MessageResponse
from app.core.dependencies import get_current_user,require_role
from app.database.redis_connection import redis_client
from redis.exceptions import RedisError

def invalidate_product_cache():
    try:
        redis_client.delete("products:all")
    except RedisError:
        print("Redis Unavailable. Product cache was not invalidated")


router = APIRouter(
    prefix="/products",
    tags=["Products"]
)




# GET all products

@router.get("/")
def get_products(
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "manager", "staff"]))
):
    cache_key = "products:all"

    # 1. Try reading from Redis
    try:
        cached_products = redis_client.get(cache_key)

        if cached_products:
            return {
                "success": True,
                "message": "Products retrieved successfully",
                "data": json.loads(cached_products)
            }

    except RedisError:
        print("Redis unavailable. Falling back to PostgreSQL.")

    # 2. Query PostgreSQL
    products = db.query(Product).options(
        joinedload(Product.category),
        joinedload(Product.supplier)
    ).all()

    # 3. Convert SQLAlchemy objects to JSON-compatible data
    product_data = [
        ProductResponse.model_validate(product).model_dump(mode="json")
        for product in products
    ]

    # 4. Try storing the result in Redis
    try:
        redis_client.set(
            cache_key,
            json.dumps(product_data),
            ex=60
        )
    except RedisError:
        print("Redis unavailable. Skipping cache storage.")

    # 5. Return response
    return {
        "success": True,
        "message": "Products retrieved successfully",
        "data": product_data
    }



# GET product by ID
@router.get("/{product_id}")
def get_product(
    product_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin","manager","staff"]))
):
    product = db.query(Product).options(joinedload(Product.category),
                                        joinedload(Product.supplier)
                                        ).filter(
        Product.id == product_id
    ).first()

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    return {
        "success": True,
        "message": "Product retrieved successfully",
        "data": product
}


# CREATE product
@router.post("/")
def create_product(
    product: ProductCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin","manager"]))
):
    new_product = Product(**product.model_dump())

    try:
        db.add(new_product)
        db.commit()
        invalidate_product_cache() #Invalidate cache
        db.refresh(new_product)
        new_product = db.query(Product).options(
                joinedload(Product.category),
                joinedload(Product.supplier)
            ).filter(
                Product.id == new_product.id
            ).first()
        
    except IntegrityError as e:
        db.rollback()
        print("Constraint name:", e.orig.diag.constraint_name)
        
        print(e.orig.diag.constraint_name)
        

        error_message = str(e.orig)

        if "fk_products_category" in error_message:
            detail = "Invalid category_id"

        elif "products_supplier_id_fkey" in error_message:
            detail = "Invalid supplier_id"

        elif "products_sku_key" in error_message:
            detail = "SKU already exists"

        else:
            detail = "Database constraint violation"

        raise HTTPException(
            status_code=409,
            detail=detail
        )

    return {
        "success": True,
        "message": "Product created successfully",
        "data": new_product
}


# PARTIALLY UPDATE product
@router.patch("/{product_id}")
def update_product(
    product_id: int,
    product: ProductUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin","manager"]))
):
    existing_product = db.query(Product).filter(
        Product.id == product_id
    ).first()

    if not existing_product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    updated_data = product.model_dump(exclude_unset=True)

    try:
        for key, value in updated_data.items():
            setattr(existing_product, key, value)

        db.commit()
        invalidate_product_cache()
        db.refresh(existing_product)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Database constraint violation. Check whether the SKU already exists."
        )

    return {
        "success": True,
        "message": "Product updated successfully",
        "data": existing_product
}


# COMPLETELY REPLACE product
@router.put("/{product_id}")
def replace_product(
    product_id: int,
    product: ProductCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin","manager"]))
    
):
    existing_product = db.query(Product).filter(
        Product.id == product_id
    ).first()

    if not existing_product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    updated_data = product.model_dump()

    try:
        for key, value in updated_data.items():
            setattr(existing_product, key, value)

        db.commit()
        invalidate_product_cache()  # Invalidate cache
        db.refresh(existing_product)

    except IntegrityError as e:
        db.rollback()
        print("Constraint name:", e.orig.diag.constraint_name)
        error_message=str(e.orig)
        
        if "fk_products_category" in error_message:
            detail="Invalid Product category"
        elif "fk_supplier" in error_message:
            detail="Invalid Supplier"
        else:
            detail="Database constraint violation. Check whether the SKU already exists."

        raise HTTPException(
            status_code=409,
            detail=detail
        )

    return {
        "success": True,
        "message": "Product replaced successfully",
        "data": existing_product
}


# DELETE product
@router.delete("/{product_id}")
def delete_product(
    product_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin"]))
):
    existing_product = db.query(Product).filter(
        Product.id == product_id
    ).first()

    if not existing_product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    try:
        db.delete(existing_product)
        db.commit()
        invalidate_product_cache()  # Invalidate cache

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Cannot delete product because it has associated records"
    )

    return {
        "success": True,
        "message": "Product deleted successfully",
        "data": None
}


@router.get("/{product_id}/supplier")
def get_product_supplier(
    product_id: int,
    db: Session = Depends(get_db)
):
    product = db.query(Product).filter(
        Product.id == product_id
    ).first()

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    if not product.supplier:
        return {"message": "No supplier assigned"}

    return {
        "product_name": product.name,
        "supplier_id": product.supplier.id,
        "supplier_name": product.supplier.name
    }
    
    
    
    
    