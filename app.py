import os
from flask import Flask, jsonify, request, render_template
from config import Config
from models import db
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)

    @app.route('/', methods=['GET'])
    def home():
        return render_template('index.html')

    @app.route('/api/medicines', methods=['GET'])
    def get_medicines():
        """
        Get list of medicines with default pagination (limit 20).
        """
        try:
            page = request.args.get('page', 1)
            limit = request.args.get('limit', 20)

            try:
                limit = int(limit)
                if limit <= 0: limit = 20
                elif limit > 50: limit = 50
            except (ValueError, TypeError):
                limit = 20

            try:
                page = int(page)
                if page <= 0: page = 1
            except (ValueError, TypeError):
                page = 1

            offset = (page - 1) * limit

            count_res = db.session.execute(text("SELECT COUNT(*) FROM medicines")).scalar()

            sql = text("""
                WITH page_ids AS (
                    SELECT id FROM medicines
                    ORDER BY id ASC
                    LIMIT :limit OFFSET :offset
                )
                SELECT 
                    m.id, m.source_id, m.brand_name, m.dosage_form, m.pack_size, m.is_discontinued, m.created_at,
                    mfg.name AS manufacturer,
                    p.price, p.currency, p.price_status,
                    mi.ingredient_order, mi.strength AS ingredient_strength,
                    ing.name AS ingredient_name
                FROM page_ids pid
                JOIN medicines m ON pid.id = m.id
                LEFT JOIN manufacturers mfg ON m.manufacturer_id = mfg.id
                LEFT JOIN prices p ON m.id = p.medicine_id
                LEFT JOIN medicine_ingredients mi ON m.id = mi.medicine_id
                LEFT JOIN ingredients ing ON mi.ingredient_id = ing.id
                ORDER BY m.id ASC, mi.ingredient_order ASC;
            """)

            rows = db.session.execute(sql, {"limit": limit, "offset": offset}).mappings().all()

            meds_dict = {}
            for r in rows:
                m_id = r['id']
                if m_id not in meds_dict:
                    meds_dict[m_id] = {
                        "id": m_id,
                        "source_id": r['source_id'],
                        "brand_name": r['brand_name'],
                        "dosage_form": r['dosage_form'],
                        "pack_size": r['pack_size'],
                        "is_discontinued": bool(r['is_discontinued']),
                        "manufacturer": r['manufacturer'] or "Unknown Manufacturer",
                        "price": float(r['price']) if r['price'] is not None else 0.0,
                        "currency": r['currency'] or "INR",
                        "created_at": r['created_at'].isoformat() if r['created_at'] else None,
                        "ingredients": []
                    }
                if r['ingredient_name']:
                    existing_orders = [i['order'] for i in meds_dict[m_id]['ingredients']]
                    ing_ord = r['ingredient_order'] or 1
                    if ing_ord not in existing_orders:
                        meds_dict[m_id]['ingredients'].append({
                            "name": r['ingredient_name'],
                            "strength": r['ingredient_strength'] or "",
                            "order": ing_ord
                        })

            results = []
            for m in meds_dict.values():
                ing_names = [i['name'] for i in m['ingredients']]
                ing_strengths = [i['strength'] for i in m['ingredients'] if i['strength']]
                m['generic_name'] = " + ".join(ing_names) if ing_names else "N/A"
                m['active_ingredient'] = " + ".join(ing_names) if ing_names else "N/A"
                m['strength'] = " + ".join(ing_strengths) if ing_strengths else "N/A"
                results.append(m)

            return jsonify({
                "count": count_res or 0,
                "page": page,
                "limit": limit,
                "results": results
            }), 200

        except SQLAlchemyError as e:
            app.logger.error(f"Database error in get_medicines: {str(e)}")
            return jsonify({"error": "Database query error. Failed to retrieve medicines."}), 500
        except Exception as e:
            app.logger.error(f"Unexpected error in get_medicines: {str(e)}")
            return jsonify({"error": "An internal server error occurred."}), 500

    @app.route('/api/medicines/search', methods=['GET'])
    def search_medicines():
        """
        Search medicines by brand_name, ingredient.name, ingredient.normalized_name, or manufacturer.name.
        Supports pagination via 'page' (default 1) and 'limit' (default 20, max 50).
        """
        try:
            raw_query = request.args.get('q')

            if raw_query is None or raw_query.strip() == "":
                return jsonify({
                    "error": "Query parameter 'q' is required and cannot be empty."
                }), 400

            user_query = raw_query.strip()
            search_pattern = f"%{user_query}%"

            # Parse pagination parameters
            page_param = request.args.get('page', 1)
            limit_param = request.args.get('limit', 20)

            try:
                limit = int(limit_param)
                if limit <= 0: limit = 20
                elif limit > 50: limit = 50
            except (ValueError, TypeError):
                limit = 20

            try:
                page = int(page_param)
                if page <= 0: page = 1
            except (ValueError, TypeError):
                page = 1

            offset = (page - 1) * limit

            # 1. Total matching unique medicine count query
            count_sql = text("""
                WITH matching_med_ids AS (
                    SELECT id FROM medicines WHERE brand_name ILIKE :term
                    UNION
                    SELECT m.id FROM medicines m WHERE m.manufacturer_id IN (
                        SELECT id FROM manufacturers WHERE name ILIKE :term
                    )
                    UNION
                    SELECT mi.medicine_id FROM medicine_ingredients mi WHERE mi.ingredient_id IN (
                        SELECT id FROM ingredients WHERE name ILIKE :term OR normalized_name ILIKE :term
                    )
                )
                SELECT COUNT(*) AS total_count FROM matching_med_ids;
            """)

            total_count = db.session.execute(count_sql, {"term": search_pattern}).scalar() or 0

            if total_count == 0:
                return jsonify({
                    "query": user_query,
                    "count": 0,
                    "page": page,
                    "limit": limit,
                    "results": []
                }), 200

            # 2. Paginated detail query
            data_sql = text("""
                WITH matching_med_ids AS (
                    SELECT id FROM medicines WHERE brand_name ILIKE :term
                    UNION
                    SELECT m.id FROM medicines m WHERE m.manufacturer_id IN (
                        SELECT id FROM manufacturers WHERE name ILIKE :term
                    )
                    UNION
                    SELECT mi.medicine_id FROM medicine_ingredients mi WHERE mi.ingredient_id IN (
                        SELECT id FROM ingredients WHERE name ILIKE :term OR normalized_name ILIKE :term
                    )
                ),
                page_ids AS (
                    SELECT id FROM matching_med_ids
                    ORDER BY id ASC
                    LIMIT :limit OFFSET :offset
                )
                SELECT 
                    m.id, m.source_id, m.brand_name, m.dosage_form, m.pack_size, m.is_discontinued, m.created_at,
                    mfg.name AS manufacturer,
                    p.price, p.currency, p.price_status,
                    mi.ingredient_order, mi.strength AS ingredient_strength,
                    ing.name AS ingredient_name
                FROM page_ids pid
                JOIN medicines m ON pid.id = m.id
                LEFT JOIN manufacturers mfg ON m.manufacturer_id = mfg.id
                LEFT JOIN prices p ON m.id = p.medicine_id
                LEFT JOIN medicine_ingredients mi ON m.id = mi.medicine_id
                LEFT JOIN ingredients ing ON mi.ingredient_id = ing.id
                ORDER BY m.id ASC, mi.ingredient_order ASC;
            """)

            rows = db.session.execute(data_sql, {
                "term": search_pattern,
                "limit": limit,
                "offset": offset
            }).mappings().all()

            meds_dict = {}
            for r in rows:
                m_id = r['id']
                if m_id not in meds_dict:
                    meds_dict[m_id] = {
                        "id": m_id,
                        "source_id": r['source_id'],
                        "brand_name": r['brand_name'],
                        "dosage_form": r['dosage_form'],
                        "pack_size": r['pack_size'],
                        "is_discontinued": bool(r['is_discontinued']),
                        "manufacturer": r['manufacturer'] or "Unknown Manufacturer",
                        "price": float(r['price']) if r['price'] is not None else 0.0,
                        "currency": r['currency'] or "INR",
                        "created_at": r['created_at'].isoformat() if r['created_at'] else None,
                        "ingredients": []
                    }
                if r['ingredient_name']:
                    existing_orders = [ing['order'] for ing in meds_dict[m_id]['ingredients']]
                    ing_ord = r['ingredient_order'] or 1
                    if ing_ord not in existing_orders:
                        meds_dict[m_id]['ingredients'].append({
                            "name": r['ingredient_name'],
                            "strength": r['ingredient_strength'] or "",
                            "order": ing_ord
                        })

            results = []
            for m in meds_dict.values():
                ing_names = [i['name'] for i in m['ingredients']]
                ing_strengths = [i['strength'] for i in m['ingredients'] if i['strength']]
                m['generic_name'] = " + ".join(ing_names) if ing_names else "N/A"
                m['active_ingredient'] = " + ".join(ing_names) if ing_names else "N/A"
                m['strength'] = " + ".join(ing_strengths) if ing_strengths else "N/A"
                results.append(m)

            return jsonify({
                "query": user_query,
                "count": total_count,
                "page": page,
                "limit": limit,
                "results": results
            }), 200

        except SQLAlchemyError as e:
            app.logger.error(f"Database error during search: {str(e)}")
            return jsonify({"error": "Database query error. Search failed."}), 500
        except Exception as e:
            app.logger.error(f"Unexpected error during search: {str(e)}")
            return jsonify({"error": "An internal server error occurred."}), 500

    return app

app = create_app()

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=True)
