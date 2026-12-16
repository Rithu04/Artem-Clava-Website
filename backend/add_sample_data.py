
import sqlite3

conn = sqlite3.connect("artem_clava.db")

sample_data = [
    ("Arun Kumar", "arun@example.com", "Interior Design", "I need a modern living room design."),
    ("Priya Sharma", "priya@example.com", "Architecture Design", "I need a house plan for a new home."),
    ("Rahul Raj", "rahul@example.com", "Home Renovation", "I want to renovate my kitchen."),
    ("Divya S", "divya@example.com", "Interior Design", "Looking for bedroom interior ideas."),
    ("Karthik M", "karthik@example.com", "Commercial Design", "Need an office interior design."),
    ("Sneha R", "sneha@example.com", "Architecture Design", "Planning to construct a two-floor house."),
    ("Vijay Anand", "vijay@example.com", "Modular Kitchen", "Need a modular kitchen quotation."),
    ("Meena K", "meena@example.com", "Home Renovation", "I want to redesign my living space."),
    ("Santhosh P", "santhosh@example.com", "Interior Design", "Need a complete apartment interior."),
    ("Anitha B", "anitha@example.com", "Consultation", "I need a consultation for my new home.")
]

count = conn.execute("SELECT COUNT(*) FROM enquiries").fetchone()[0]

if count == 0:
    conn.executemany(
        """INSERT INTO enquiries (name, email, service, message)
           VALUES (?, ?, ?, ?)""",
        sample_data
    )
    conn.commit()
    print("10 sample enquiries added successfully!")
else:
    print(f"Database already contains {count} records. No data added.")

conn.close()
