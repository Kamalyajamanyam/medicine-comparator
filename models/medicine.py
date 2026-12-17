from datetime import datetime
from models import db

class Manufacturer(db.Model):
    __tablename__ = 'manufacturers'

    id = db.Column(db.BigInteger, primary_key=True)
    name = db.Column(db.String(255), nullable=False, unique=True)
    created_at = db.Column(db.DateTime(timezone=True), default=datetime.utcnow)

class Ingredient(db.Model):
    __tablename__ = 'ingredients'

    id = db.Column(db.BigInteger, primary_key=True)
    name = db.Column(db.String(255), nullable=False, unique=True)
    normalized_name = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=datetime.utcnow)

class Medicine(db.Model):
    __tablename__ = 'medicines'

    id = db.Column(db.BigInteger, primary_key=True)
    source_id = db.Column(db.String(50), nullable=False)
    brand_name = db.Column(db.String(255), nullable=False)
    manufacturer_id = db.Column(db.BigInteger, db.ForeignKey('manufacturers.id', ondelete='SET NULL'), nullable=True)
    dosage_form = db.Column(db.String(100), nullable=False, default='Unknown')
    pack_size = db.Column(db.String(255), nullable=True)
    is_discontinued = db.Column(db.Boolean, nullable=False, default=False)
    source_dataset = db.Column(db.String(100), nullable=False, default='Indian Medicine Dataset')
    created_at = db.Column(db.DateTime(timezone=True), default=datetime.utcnow)

    manufacturer_rel = db.relationship('Manufacturer', backref='medicines', lazy=True)

class MedicineIngredient(db.Model):
    __tablename__ = 'medicine_ingredients'

    id = db.Column(db.BigInteger, primary_key=True)
    medicine_id = db.Column(db.BigInteger, db.ForeignKey('medicines.id', ondelete='CASCADE'), nullable=False)
    ingredient_id = db.Column(db.BigInteger, db.ForeignKey('ingredients.id', ondelete='RESTRICT'), nullable=False)
    strength = db.Column(db.String(100), nullable=True)
    ingredient_order = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.DateTime(timezone=True), default=datetime.utcnow)

    medicine = db.relationship('Medicine', backref='ingredients_rel', lazy=True)
    ingredient = db.relationship('Ingredient', lazy=True)

class Price(db.Model):
    __tablename__ = 'prices'

    id = db.Column(db.BigInteger, primary_key=True)
    medicine_id = db.Column(db.BigInteger, db.ForeignKey('medicines.id', ondelete='CASCADE'), nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False, default=0.00)
    currency = db.Column(db.String(10), nullable=False, default='INR')
    price_status = db.Column(db.String(20), nullable=False, default='VALID')
    recorded_date = db.Column(db.Date, default=datetime.utcnow)
    source = db.Column(db.String(100), nullable=False, default='Indian Medicine Dataset')
    created_at = db.Column(db.DateTime(timezone=True), default=datetime.utcnow)

    medicine = db.relationship('Medicine', backref='prices_rel', lazy=True)
