"""
setup_db.py
-----------
Creates a sample SQLite database (an online store) with realistic fake data
so you have something to query with the SQL agent.
"""

import random
import sqlite3

from faker import Faker

DB_PATH = "store.db"
fake = Faker()
random.seed(42)
Faker.seed(42)

CATEGORIES = ["Electronics", "Clothing", "Home & Kitchen", "Books", "Sports", "Toys"]
STATUSES = ["pending", "shipped", "delivered", "cancelled"]


def create_schema(conn):
    cur = conn.cursor()
    cur.executescript(
        """
        DROP TABLE IF EXISTS order_items;
        DROP TABLE IF EXISTS orders;
        DROP TABLE IF EXISTS products;
        DROP TABLE IF EXISTS customers;

        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            city TEXT NOT NULL,
            signup_date DATE NOT NULL
        );

        CREATE TABLE products (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL
        );

        CREATE TABLE orders (
            id INTEGER PRIMARY KEY,
            customer_id INTEGER NOT NULL,
            order_date DATE NOT NULL,
            status TEXT NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES customers (id)
        );

        CREATE TABLE order_items (
            id INTEGER PRIMARY KEY,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders (id),
            FOREIGN KEY (product_id) REFERENCES products (id)
        );
        """
    )
    conn.commit()


def seed_customers(conn, n=50):
    cur = conn.cursor()
    ids = []
    for _ in range(n):
        signup = fake.date_between(start_date="-2y", end_date="today")
        cur.execute(
            "INSERT INTO customers (name, email, city, signup_date) VALUES (?, ?, ?, ?)",
            (fake.name(), fake.email(), fake.city(), signup.isoformat()),
        )
        ids.append(cur.lastrowid)
    conn.commit()
    return ids


def seed_products(conn, n=30):
    cur = conn.cursor()
    ids = []
    for _ in range(n):
        category = random.choice(CATEGORIES)
        price = round(random.uniform(5, 500), 2)
        cur.execute(
            "INSERT INTO products (name, category, price) VALUES (?, ?, ?)",
            (fake.word().capitalize() + " " + category.split()[0], category, price),
        )
        ids.append(cur.lastrowid)
    conn.commit()
    return ids


def seed_orders(conn, customer_ids, product_ids, n=150):
    cur = conn.cursor()
    for _ in range(n):
        customer_id = random.choice(customer_ids)
        order_date = fake.date_between(start_date="-1y", end_date="today")
        status = random.choice(STATUSES)
        cur.execute(
            "INSERT INTO orders (customer_id, order_date, status) VALUES (?, ?, ?)",
            (customer_id, order_date.isoformat(), status),
        )
        order_id = cur.lastrowid

        for _ in range(random.randint(1, 4)):
            product_id = random.choice(product_ids)
            quantity = random.randint(1, 5)
            cur.execute(
                "INSERT INTO order_items (order_id, product_id, quantity) VALUES (?, ?, ?)",
                (order_id, product_id, quantity),
            )
    conn.commit()


def main():
    conn = sqlite3.connect(DB_PATH)
    create_schema(conn)
    customer_ids = seed_customers(conn)
    product_ids = seed_products(conn)
    seed_orders(conn, customer_ids, product_ids)
    conn.close()
    print(f"Created {DB_PATH} with sample data:")
    print(f"  - {len(customer_ids)} customers")
    print(f"  - {len(product_ids)} products")
    print("  - 150 orders with order items")


if __name__ == "__main__":
    main()
