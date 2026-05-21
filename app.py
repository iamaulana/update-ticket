from flask import Flask, render_template, request, jsonify
import pymysql
import os
from dotenv import load_dotenv
import time
from waitress import serve

BASE_DIR = os.path.dirname(__file__)
load_dotenv(os.path.join(BASE_DIR, ".env"))

app = Flask(__name__)

# ================= ENV =================
DATABASE_HOST = os.getenv("DATABASE_HOST")
DATABASE_PORT = int(os.getenv("DATABASE_PORT", 3306))
DATABASE_USER = os.getenv("DATABASE_USER")
DATABASE_PASS = os.getenv("DATABASE_PASS")
DATABASE_SCHEMA = os.getenv("DATABASE_SCHEMA")

DWH_HOST = os.getenv("DWH_HOST")
DWH_PORT = int(os.getenv("DWH_PORT", 3307))
DWH_USER = os.getenv("DWH_USER")
DWH_PASS = os.getenv("DWH_PASS")
DWH_SCHEMA = os.getenv("DWH_SCHEMA")


# ================= CONNECTION =================
def get_dwh_conn():
    return pymysql.connect(
        host=DWH_HOST,
        user=DWH_USER,
        password=DWH_PASS,
        database=DWH_SCHEMA,
        port=DWH_PORT,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True
    )

def get_int_conn():
    return pymysql.connect(
        host=DATABASE_HOST,
        user=DATABASE_USER,
        password=DATABASE_PASS,
        database=DATABASE_SCHEMA,
        port=DATABASE_PORT,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True
    )


# ================= HOME =================
@app.route("/")
def index():
    return render_template("index.html")


# ================= SEARCH =================
@app.route("/search_ticket", methods=["POST"])
def search_ticket():

    try:
        data = request.get_json()
        ticket_id = data.get("ticket_id")

        if not ticket_id:
            return jsonify({"status": "error", "message": "ticket_id kosong"})

        conn = get_dwh_conn()

        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    ticket_id,
                    priority_id,
                    priority_name,
                    impact_id,
                    impact_name,
                    subject
                FROM report_ticket
                WHERE ticket_id = %s
                LIMIT 1
            """, (ticket_id,))

            result = cursor.fetchone()

        if not result:
            return jsonify({"status": "error", "message": "Ticket tidak ditemukan"})

        return jsonify({"status": "success", "data": result})

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ================= UPDATE =================
@app.route("/update_ticket", methods=["POST"])
def update_ticket():

    conn_dwh = None
    conn_int = None

    try:

        data = request.get_json()

        ticket_id = data.get("ticket_id")
        priority_id = data.get("priority_id")
        priority_name = data.get("priority_name")
        impact_id = data.get("impact_id")
        impact_name = data.get("impact_name")

        if not ticket_id:
            return jsonify({
                "status": "error",
                "message": "ticket_id kosong"
            })

        # ================= CONNECT =================
        conn_dwh = get_dwh_conn()
        conn_int = get_int_conn()

        # ================= 1. UPDATE DWH =================
        with conn_dwh.cursor() as cursor:
            cursor.execute("""
                UPDATE report_ticket
                SET priority_id=%s,
                    priority_name=%s,
                    impact_id=%s,
                    impact_name=%s
                WHERE ticket_id=%s
            """, (
                priority_id,
                priority_name,
                impact_id,
                impact_name,
                ticket_id
            ))

        # ================= 2. UPDATE INTERAKSI =================
        with conn_int.cursor() as cursor:
            cursor.execute("""
                UPDATE ticket
                SET priority_id=%s,
                    impact_id=%s
                WHERE id=%s
            """, (
                priority_id,
                impact_id,
                ticket_id
            ))

        # ================= 3. UPDATE HISTORY (ONLY priority_id) =================
        with conn_int.cursor() as cursor:
            cursor.execute("""
                UPDATE ticket_history
                SET priority_id=%s
                WHERE ticket_id=%s
            """, (
                priority_id,
                ticket_id
            ))

        return jsonify({
            "status": "success",
            "message": "Update sukses (DWH + Ticket + History)"
        })

    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

    finally:
        if conn_dwh:
            conn_dwh.close()
        if conn_int:
            conn_int.close()


# ================= RUN =================


if __name__ == "__main__":
    serve(app, host="0.0.0.0", port=10000)