from flask import Flask, render_template, request, redirect, url_for, session
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
from time import sleep
from random import randint
from datetime import datetime, timedelta
import re

app = Flask(__name__)

# Secret key for session management
app.secret_key = 'your_secret_key'

# Database connection setup
db_config = {
    'user': 'root',  # Replace with your DB username
    'password': 'Edwin@2003',  # Replace with your DB password
    'host': 'localhost',
    'database': 'job_db'  # Replace with your DB name
}

def create_connection():
    return mysql.connector.connect(**db_config)

# Create tables if they don't exist
def create_tables():
    connection = create_connection()
    cursor = connection.cursor()
    
    create_users_table_query = """
    CREATE TABLE IF NOT EXISTS users (
        id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(255) UNIQUE,
        password VARCHAR(255),
        first_name VARCHAR(255),
        last_name VARCHAR(255),
        email VARCHAR(255),
        mobile_number VARCHAR(15),
        work_status ENUM('experienced', 'fresher') DEFAULT 'fresher'
    )
    """

    create_jobs_table_query = """
    CREATE TABLE IF NOT EXISTS jobs (
        id INT AUTO_INCREMENT PRIMARY KEY,
        job_title VARCHAR(255),
        company_name VARCHAR(255),
        rating VARCHAR(50),
        experience VARCHAR(50),
        location VARCHAR(255),
        min_requirements TEXT,
        user_id INT,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    """
    
    create_search_history_table_query = """
    CREATE TABLE IF NOT EXISTS search_history (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT,
        job_title VARCHAR(255),
        search_date DATETIME,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    """
    
    cursor.execute(create_users_table_query)
    cursor.execute(create_jobs_table_query)
    cursor.execute(create_search_history_table_query)
    connection.commit()
    cursor.close()
    connection.close()
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        first_name = request.form['first_name']
        last_name = request.form['last_name']
        email = request.form['email']
        mobile_number = request.form['mobile_number']
        work_status = request.form['work_status']
        
        # Check if the passwords match
        if password != confirm_password:
            return "Passwords do not match. Please try again."

        # Hash the password before storing it in the database
        hashed_password = generate_password_hash(password)

        connection = create_connection()
        cursor = connection.cursor()

        # Check if the username already exists
        cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
        existing_user = cursor.fetchone()

        if existing_user:
            return "Username already exists. Please choose another one."

        # Insert the new user into the database with additional details
        insert_query = """
        INSERT INTO users (username, password, first_name, last_name, email, mobile_number, work_status)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(insert_query, (username, hashed_password, first_name, last_name, email, mobile_number, work_status))
        connection.commit()
        cursor.close()
        connection.close()

        return redirect(url_for('login'))  # Redirect to login page after registration
    
    return render_template('register.html')

# Login Route
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        connection = create_connection()
        cursor = connection.cursor()
        
        # Query the database to find the user with the given username
        cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
        user = cursor.fetchone()  # Fetch the user data
        
        cursor.close()
        connection.close()

        if user and check_password_hash(user[2], password):  # user[2] is the hashed password
            # Password matches, so set the session and log in the user
            session['user_id'] = user[0]  # Store the user's ID in the session
            return redirect(url_for('homepage'))  # Redirect to the homepage
        else:
            return "Invalid credentials, please try again."  # Invalid login credentials
    
    return render_template('login.html')

@app.route('/homepage')
def homepage():
    if 'user_id' not in session:  # Check if the user is logged in
        return redirect(url_for('login'))
    return render_template('homepage.html')  # Render a dedicated homepage template

@app.route('/logout')
def logout():
    session.pop('user_id', None)  # Remove the user ID from the session
    return redirect(url_for('index'))  # Redirect to the login page


# Index Page (Job Search)
from flask import redirect, url_for, request, render_template

@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        # Capture form data
        job_title = request.form['job_title']
        experience = request.form.get('experience')
        location = request.form.get('location')
        rating = request.form.get('rating')
        date_posted = request.form.get('date_posted')  # Capture date posted filter
        print(f"Date Posted Filter: {date_posted}")  # Debugging print

        # Record the search history (assuming you have this function defined)
        record_search_history(job_title)
        
        # Optionally, scrape the jobs here, or you can do it in the results route
        scrape_jobs(job_title, experience, location, rating, date_posted)
        
        # Redirect to the results page with query parameters
        return redirect(url_for('results', job_title=job_title, experience=experience, location=location, rating=rating, date_posted=date_posted))
    
    return render_template('index.html')



from datetime import datetime, timedelta
from flask import request, render_template

@app.route('/results', methods=['GET', 'POST'])
def results():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    connection = create_connection()
    cursor = connection.cursor()

    user_id = session['user_id']  # Get the logged-in user's ID

    # Retrieve filter criteria from the URL parameters (using request.args)
    job_title = request.args.get('job_title')
    experience = request.args.get('experience')
    location = request.args.get('location')
    rating = request.args.get('rating')
    date_posted = request.args.get('date_posted')  # Retrieve date posted filter
    print(job_title, experience, location, rating, date_posted)  # Debugging print

    # Build dynamic query based on selected filters
    query = "SELECT job_title, company_name, rating, experience, location, min_requirements, date_posted FROM jobs WHERE user_id = %s"
    conditions = [user_id]

    # Apply Experience filter
    if experience:
        if experience == "5+":
            query += " AND CAST(SUBSTRING_INDEX(SUBSTRING_INDEX(experience, '-', -1), ' ', 1) AS UNSIGNED) >= 5"
        else:
            min_experience, max_experience = map(int, experience.split('-'))
            query += """
                AND CAST(SUBSTRING_INDEX(experience, '-', 1) AS UNSIGNED) <= %s
                AND CAST(SUBSTRING_INDEX(SUBSTRING_INDEX(experience, '-', -1), ' ', 1) AS UNSIGNED) >= %s
            """
            conditions.extend([max_experience, min_experience])

    # Apply Location filter
    if location:
        query += " AND LOWER(location) LIKE LOWER(%s)"
        conditions.append(f"%{location}%")  # Use LIKE to allow partial matches

    # Apply Rating filter
    if rating:
        if rating == "none":
            query += " AND rating IS NULL"
        else:
            min_rating, max_rating = map(float, rating.split('-'))
            query += " AND rating BETWEEN %s AND %s"
            conditions.extend([min_rating, max_rating])

    # Apply Date Posted filter
    if date_posted:
        try:
            date_limit = datetime.now() - timedelta(days=int(date_posted))
            query += " AND date_posted >= %s"
            conditions.append(date_limit)
        except ValueError:
            print("Invalid date_posted filter value")
            date_posted = None  # Reset date_posted if invalid

    # Execute the query
    cursor.execute(query, conditions)
    jobs = cursor.fetchall()

    # Convert the results into a list of dictionaries with "days ago" calculation
    columns = ['job_title', 'company_name', 'rating', 'experience', 'location', 'min_requirements', 'date_posted']
    jobs = [dict(zip(columns, job)) for job in jobs]

    for job in jobs:
        job_date = job['date_posted']
        
        # Ensure that job_date is not None and is a datetime object
        if job_date:
            # Convert job_date to a datetime object if it's in string format
            if isinstance(job_date, str):
                job_date = datetime.fromisoformat(job_date)
            
            # Calculate the 'X days ago' format
            days_ago = (datetime.now() - job_date).days
            if days_ago == 0:
                job['days_ago'] = "Today"
            elif days_ago == 1:
                job['days_ago'] = "1 day ago"
            else:
                job['days_ago'] = f"{days_ago} days ago"
        else:
            job['days_ago'] = "Unknown"  # Handle cases where date_posted is None or invalid

    cursor.close()
    connection.close()

    # Render the results page with the jobs data
    return render_template('results.html', jobs=jobs)

def scrape_jobs(job_title, experience, location, rating, date_posted):
    create_tables()
    
    # Set up headless options for Selenium
    options = Options()
    options.headless = True  # Run in headless mode (no browser window)
    
    # Use ChromeDriverManager to get the appropriate driver version
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    
    # Create the search URL for the given job title
    url = f"https://www.naukri.com/{job_title.replace(' ', '-')}-jobs"
    driver.get(url)
    sleep(randint(5, 10))  # Sleep to let the page load

    # Get the page source after it's loaded
    page_source = driver.page_source
    soup = BeautifulSoup(page_source, 'html.parser')
    
    # Find all job listings on the page
    page_jobs = soup.find_all("div", class_="srp-jobtuple-wrapper")
    
    # Database connection to store the jobs
    connection = create_connection()
    cursor = connection.cursor()
    user_id = session['user_id']  # Get the logged-in user's ID
    
    # Clear previous search results for this user (optional)
    cursor.execute("DELETE FROM jobs WHERE user_id = %s", (user_id,))
    
    for job in page_jobs:
        job = BeautifulSoup(str(job), 'html.parser')
        row1 = job.find('div', class_="row1")
        row2 = job.find('div', class_="row2")
        row3 = job.find('div', class_="row3")
        row4 = job.find('div', class_="row4")
        row6 = job.find('div', class_="row6")

        job_title = row1.a.text.strip()
        company_name = row2.span.a.text.strip()
        rating_a = row2.span
        rating = extract_rating(rating_a)
        
        job_details = row3.find('div', class_="job-details")
        ex_wrap = job_details.find('span', class_="exp-wrap").span.span.text.strip()
        location = job_details.find('span', class_="loc-wrap ver-line").span.span.text.strip()
        min_requirements = row4.span.text.strip() if row4 and row4.span else "Not specified"
        
        # Extract the "Days Ago" or "Hours Ago" text
        date_posted_span = row6.find('span', class_="job-post-day")
        date_posted_text = date_posted_span.text.strip() if date_posted_span else "Not specified"
        
        # Convert relative date (e.g., "2 Days Ago") to an actual date
        if date_posted_text != "Not specified":
            match = re.match(r"(\d+)\s*(day|hour)s?\s*ago", date_posted_text.lower())
            if match:
                number = int(match.group(1))  # Ensure number is an integer
                unit = match.group(2)
                
                if unit == "day":
                    date_posted_obj = datetime.now() - timedelta(days=number)
                elif unit == "hour":
                    date_posted_obj = datetime.now() - timedelta(hours=number)
                else:
                    date_posted_obj = datetime.now()
            else:
                date_posted_obj = datetime.now()
        else:
            date_posted_obj = None
        
        # Apply the date filter logic here if date_posted is not empty
        if date_posted:
            date_limit = datetime.now() - timedelta(days=int(date_posted))
            if date_posted_obj < date_limit:
                continue  # Skip this job if it's older than the selected filter

        # Insert job data into the database
        insert_query = """
        INSERT INTO jobs (job_title, company_name, rating, experience, location, min_requirements, date_posted, user_id)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """
        data = (job_title, company_name, rating, ex_wrap, location, min_requirements, date_posted_obj, user_id)
        cursor.execute(insert_query, data)

    connection.commit()
    cursor.close()
    connection.close()
    driver.quit()  # Quit the driver after the job scraping is done




def extract_rating(rating_a):
    if rating_a is None or rating_a.find('span', class_="main-2") is None:
        return "None"
    else:
        return rating_a.find('span', class_="main-2").text

def record_search_history(job_title):
    # Record the user's search history
    connection = create_connection()
    cursor = connection.cursor()
    
    # Get the user ID from session
    user_id = session['user_id']
    
    # Get the current datetime for search_date
    search_date = datetime.now()
    
    # Insert the search history into the database
    insert_query = """
    INSERT INTO search_history (user_id, job_title, search_date)
    VALUES (%s, %s, %s)
    """
    cursor.execute(insert_query, (user_id, job_title, search_date))
    connection.commit()
    cursor.close()
    connection.close()

# @app.route('/homeresults', methods=['POST'])
# def homeresults():
#     # Capture form data
#     job_title = request.form['job_title']
#     experience = request.form.get('experience')
#     location = request.form.get('location')
#     rating = request.form.get('rating')
#     date_posted = request.form.get('date_posted')

#     # Debugging print to verify input
#     print(f"Job Title: {job_title}, Experience: {experience}, Location: {location}, Rating: {rating}, Date Posted: {date_posted}")

#     # Establish a database connection
#     connection = create_connection()
#     cursor = connection.cursor()

#     # Build dynamic query based on filters
#     query = "SELECT job_title, company_name, rating, experience, location, min_requirements, date_posted FROM jobs WHERE 1=1"
#     conditions = []

#     if job_title:
#         query += " AND LOWER(job_title) LIKE LOWER(%s)"
#         conditions.append(f"%{job_title}%")
    
#     if experience:
#         if experience == "5+":
#             query += " AND CAST(SUBSTRING_INDEX(SUBSTRING_INDEX(experience, '-', -1), ' ', 1) AS UNSIGNED) >= 5"
#         else:
#             min_experience, max_experience = map(int, experience.split('-'))
#             query += """
#                 AND CAST(SUBSTRING_INDEX(experience, '-', 1) AS UNSIGNED) <= %s
#                 AND CAST(SUBSTRING_INDEX(SUBSTRING_INDEX(experience, '-', -1), ' ', 1) AS UNSIGNED) >= %s
#             """
#             conditions.extend([max_experience, min_experience])

#     if location:
#         query += " AND LOWER(location) LIKE LOWER(%s)"
#         conditions.append(f"%{location}%")

#     if rating:
#         if rating == "none":
#             query += " AND rating IS NULL"
#         else:
#             min_rating, max_rating = map(float, rating.split('-'))
#             query += " AND rating BETWEEN %s AND %s"
#             conditions.extend([min_rating, max_rating])

#     if date_posted:
#         try:
#             date_limit = datetime.now() - timedelta(days=int(date_posted))
#             query += " AND date_posted >= %s"
#             conditions.append(date_limit)
#         except ValueError:
#             print("Invalid date_posted filter value")
#             date_posted = None

#     # Execute the query
#     cursor.execute(query, conditions)
#     jobs = cursor.fetchall()

#     # Close the connection
#     cursor.close()
#     connection.close()

#     # Format the results for rendering
#     columns = ['job_title', 'company_name', 'rating', 'experience', 'location', 'min_requirements', 'date_posted']
#     jobs = [dict(zip(columns, job)) for job in jobs]

#     for job in jobs:
#         job_date = job['date_posted']
#         if job_date:
#             if isinstance(job_date, str):
#                 job_date = datetime.fromisoformat(job_date)
#             days_ago = (datetime.now() - job_date).days
#             job['days_ago'] = "Today" if days_ago == 0 else f"{days_ago} days ago"
#         else:
#             job['days_ago'] = "Unknown"

#     # Render the results page
#     return render_template('results.html', jobs=jobs)

@app.route('/login_first')
def login_first():
    return render_template('login_first.html')


if __name__ == '__main__':
    app.run(debug=True)     
