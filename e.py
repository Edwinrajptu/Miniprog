import mysql.connector

def test_db_connection():
    try:
        # Define database connection
        db_connection = mysql.connector.connect(
            host="localhost",
            user="root",
            password="Edwin@2003",
            database="job_db"
        )

        if db_connection.is_connected():
            print("Successfully connected to the database")

            # Create a cursor to interact with the database
            cursor = db_connection.cursor()
            cursor.execute("SELECT DATABASE();")  # Check the current database

            # Fetch and print the result
            current_database = cursor.fetchone()
            print(f"Current Database: {current_database[0]}")

            # Close the cursor and connection
            cursor.close()
            db_connection.close()
            print("Database connection closed.")
        else:
            print("Failed to connect to the database")
    
    except mysql.connector.Error as err:
        print(f"Error: {err}")

if __name__ == "__main__":
    test_db_connection()
