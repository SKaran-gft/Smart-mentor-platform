from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from datetime import datetime
import json
import os
import random
from dotenv import load_dotenv
from pymongo import MongoClient
import hashlib

try:
    import google.generativeai as genai
except Exception as e:
    genai = None
    print(f"Warning: google-generativeai unavailable ({e}). AI features will be disabled.")

load_dotenv()

app = Flask(__name__)
app.secret_key = "1234@"


GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
model = None
if genai and GEMINI_API_KEY and GEMINI_API_KEY != 'your_gemini_api_key_here':
    try:
        genai.configure(api_key=GEMINI_API_KEY)
        model = genai.GenerativeModel('gemini-2.0-flash-exp')
    except Exception as e:
        print(f"Warning: Gemini setup failed ({e}). AI features will be disabled.")
elif not GEMINI_API_KEY or GEMINI_API_KEY == 'your_gemini_api_key_here':
    print("Warning: Gemini API key not configured. AI features will be disabled.")
MONGODB_CONNECTION = os.getenv('MONGODB_CONNECTION_STRING', 'mongodb://localhost:27017/')
DATABASE_NAME = os.getenv('DATABASE_NAME', 'skillshare_learning')

try:
    mongo_client = MongoClient(MONGODB_CONNECTION, serverSelectionTimeoutMS=3000)
    db = mongo_client[DATABASE_NAME]
    mongo_client.admin.command('ping')
    print("Successfully connected to MongoDB!")
except Exception as e:
    print(f"Failed to connect to MongoDB: {e}")
    db = None


users_data = {}

# Task pool for dynamic weekly assignments
TASK_POOL = [
    {"title": "Introduction to AI", "description": "Learn the basics of Artificial Intelligence", "points": 50, "category": "AI", "difficulty": "beginner"},
    {"title": "Basic Keys of AI", "description": "Understanding fundamental AI concepts", "points": 60, "category": "AI", "difficulty": "beginner"},
    {"title": "Machine Learning Basics", "description": "Introduction to ML algorithms", "points": 70, "category": "ML", "difficulty": "intermediate"},
    {"title": "Neural Networks", "description": "Understanding deep learning concepts", "points": 80, "category": "AI", "difficulty": "advanced"},
    {"title": "Conditional Statements", "description": "Learn if-else logic in programming", "points": 50, "category": "Programming", "difficulty": "beginner"},
    {"title": "Loops and Iterations", "description": "Master for and while loops", "points": 60, "category": "Programming", "difficulty": "beginner"},
    {"title": "Functions and Modules", "description": "Create reusable code blocks", "points": 70, "category": "Programming", "difficulty": "intermediate"},
    {"title": "Object-Oriented Programming", "description": "Learn classes and objects", "points": 80, "category": "Programming", "difficulty": "intermediate"},
    {"title": "Data Structures", "description": "Arrays, lists, and dictionaries", "points": 75, "category": "Programming", "difficulty": "intermediate"},
    {"title": "Algorithms Basics", "description": "Sorting and searching algorithms", "points": 85, "category": "Algorithms", "difficulty": "advanced"},
    {"title": "Database Fundamentals", "description": "SQL and database design", "points": 65, "category": "Database", "difficulty": "beginner"},
    {"title": "Web Development Basics", "description": "HTML, CSS, and JavaScript", "points": 70, "category": "Web", "difficulty": "beginner"},
    {"title": "API Development", "description": "REST APIs and endpoints", "points": 80, "category": "Web", "difficulty": "intermediate"},
    {"title": "Cloud Computing Intro", "description": "Understanding cloud services", "points": 75, "category": "Cloud", "difficulty": "intermediate"},
    {"title": "DevOps Basics", "description": "CI/CD and deployment", "points": 85, "category": "DevOps", "difficulty": "advanced"},
    {"title": "Cybersecurity Fundamentals", "description": "Security principles and practices", "points": 70, "category": "Security", "difficulty": "intermediate"},
    {"title": "Mobile App Development", "description": "Creating mobile applications", "points": 80, "category": "Mobile", "difficulty": "intermediate"},
    {"title": "Data Analysis", "description": "Working with data and statistics", "points": 75, "category": "Data", "difficulty": "intermediate"},
    {"title": "Project Management", "description": "Agile and project planning", "points": 60, "category": "Management", "difficulty": "beginner"},
    {"title": "Version Control (Git)", "description": "Source code management", "points": 55, "category": "Tools", "difficulty": "beginner"}
]

def get_week_number_for_user(username):
    """Get current week number for a user based on their start date"""
    user_data = users_data.get(username, {})
    created_date = user_data.get('created_date')
    
    if not created_date:
        return 1
    
    try:
        start_date = datetime.fromisoformat(created_date)
        current_date = datetime.now()
        days_diff = (current_date - start_date).days
        week_number = (days_diff // 7) + 1
        return max(1, week_number)
    except Exception:
        return 1

def generate_weekly_tasks(username, week_number):
    """Generate 7 daily tasks for a specific week for a user"""
    # Create a deterministic seed based on username and week
    seed_string = f"{username}_{week_number}"
    seed = int(hashlib.md5(seed_string.encode()).hexdigest(), 16) % (2**32)
    
    # Use the seed to create consistent random selection
    rng = random.Random(seed)
    
    # Select 7 tasks from the pool, ensuring variety
    available_tasks = TASK_POOL.copy()
    selected_tasks = {}
    
    for day in range(1, 8):  # 7 days in a week
        if available_tasks:
            task = rng.choice(available_tasks)
            available_tasks.remove(task)  # Avoid duplicates within the week
            
            # Add date and unique ID
            task_copy = task.copy()
            task_copy['date'] = datetime.now().strftime('%Y-%m-%d')
            task_copy['week'] = week_number
            task_copy['day'] = day
            
            selected_tasks[day] = task_copy
    
    return selected_tasks

def get_user_weekly_tasks(username):
    """Get current week's tasks for a user"""
    week_number = get_week_number_for_user(username)
    return generate_weekly_tasks(username, week_number)

def initialize_mongodb_collections():
    """Initialize MongoDB collections with proper indexes"""
    if db is None:
        return
    
    try:
        # Create collections and indexes
        collections = {
            'quiz_results': ['user_id', 'task_id', 'timestamp'],
            'user_progress': ['user_id', 'week_number'],
            'user_interactions': ['user_id', 'timestamp'],
            'weekly_tasks': ['user_id', 'week_number'],
            'completed_tasks': ['user_id', 'task_id', 'completion_date'],
            'user_stats': ['user_id']
        }
        
        for collection_name, index_fields in collections.items():
            collection = db[collection_name]
            for field in index_fields:
                collection.create_index(field)
        
        print("MongoDB collections initialized successfully!")
    except Exception as e:
        print(f"Error initializing MongoDB collections: {e}")

def store_task_completion(username, task_id, task_data, score=0):
    """Store task completion in MongoDB"""
    if db is None:
        return
    
    try:
        completion_doc = {
            'user_id': username,
            'task_id': task_id,
            'task_title': task_data.get('title', ''),
            'task_category': task_data.get('category', ''),
            'task_difficulty': task_data.get('difficulty', ''),
            'points_earned': task_data.get('points', 0),
            'quiz_score': score,
            'completion_date': datetime.now(),
            'week_number': get_week_number_for_user(username)
        }
        
        db.completed_tasks.insert_one(completion_doc)
        update_user_stats(username)
        
    except Exception as e:
        print(f"Error storing task completion: {e}")

def update_user_stats(username):
    """Update user statistics in MongoDB"""
    if db is None:
        return
    
    try:
        # Calculate user statistics
        completed_tasks = list(db.completed_tasks.find({'user_id': username}))
        total_points = sum(task.get('points_earned', 0) for task in completed_tasks)
        total_quiz_score = sum(task.get('quiz_score', 0) for task in completed_tasks)
        avg_quiz_score = total_quiz_score / len(completed_tasks) if completed_tasks else 0
        
        # Count tasks by category
        categories = {}
        for task in completed_tasks:
            category = task.get('task_category', 'Other')
            categories[category] = categories.get(category, 0) + 1
        
        # Update or insert user stats
        stats_doc = {
            'user_id': username,
            'total_tasks_completed': len(completed_tasks),
            'total_points': total_points,
            'average_quiz_score': round(avg_quiz_score, 2),
            'categories_completed': categories,
            'last_updated': datetime.now(),
            'current_week': get_week_number_for_user(username),
            'current_level': calculate_user_level(total_points)
        }
        
        db.user_stats.update_one(
            {'user_id': username},
            {'$set': stats_doc},
            upsert=True
        )
        
    except Exception as e:
        print(f"Error updating user stats: {e}")

def calculate_user_level(total_points):
    """Calculate user level based on total points"""
    if total_points < 100:
        return 1
    elif total_points < 300:
        return 2
    elif total_points < 600:
        return 3
    elif total_points < 1000:
        return 4
    elif total_points < 1500:
        return 5
    else:
        return min(10, 5 + (total_points - 1500) // 500)

def load_user_data():
    """Load user data from file"""
    global users_data
    if os.path.exists('user_data.json'):
        try:
            with open('user_data.json', 'r') as f:
                users_data = json.load(f)
        except Exception:
            users_data = {}

def save_user_data():
    """Save user data to file"""
    try:
        with open('user_data.json', 'w') as f:
            json.dump(users_data, f)
    except Exception:
        pass

# Initialize
load_user_data()
if db is not None:
    initialize_mongodb_collections()

PAGE_TITLES = {
    'home': 'Skill Share',
    'signin': 'Sign In - Skill Share',
    'daily-task': 'Daily Tasks - Skill Share',
    'profile': 'Profile - Skill Share',
    'level': 'Level Progression - Skill Share',
    'information': 'Gamified Challenges Schedule - Skill Share',
}


def render_page(active_page, **context):
    """Render the unified index template with the requested page section."""
    username = session.get('username', '')
    user_progress = users_data.get(username, {}) if username else {}

    defaults = {
        'active_page': active_page,
        'page_title': PAGE_TITLES.get(active_page, 'Skill Share'),
        'tasks': {},
        'completed_tasks': [],
        'current_week': 1,
        'user_score': user_progress.get('score', 0),
        'username': username,
        'user_data': user_progress,
        'current_level': user_progress.get('current_level', 1),
    }
    defaults.update(context)
    return render_template('index.html', **defaults)


@app.route('/')
def home():
    return render_page('home')

@app.route("/signin", methods=["GET", "POST"])
def signin():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        email = request.form.get("email")
        mobile = request.form.get("mobile")
        
        if not username or not password:
            flash("Username and password are required", "error")
            return render_page("signin")
        
        # Create new user or validate existing user
        if username not in users_data:
            users_data[username] = {
                'password': password,
                'email': email,
                'mobile': mobile,
                'score': 0,
                'current_level': 1,
                'completed_daily_tasks': [],
                'created_date': datetime.now().isoformat()
            }
            save_user_data()
            flash(f"Welcome {username}! Account created successfully.", "success")
        else:
            if users_data[username]['password'] != password:
                flash("Invalid credentials", "error")
                return render_page("signin")
            flash(f"Welcome back {username}!", "success")
        
        session['username'] = username
        return redirect(url_for("home"))
    
    return render_page("signin")

@app.route('/logout')
def logout():
    """Logout user and clear session"""
    username = session.get('username', 'User')
    session.clear()
    flash(f"Goodbye {username}! You have been logged out successfully.", "success")
    return redirect(url_for('home'))

@app.route('/daily-task')
def daily_task():
    """Render daily tasks page with dynamic weekly content"""
    if 'username' not in session:
        flash("Please sign in to access daily tasks", "error")
        return redirect(url_for('signin'))
    
    username = session['username']
    user_progress = users_data.get(username, {})
    completed_tasks = user_progress.get('completed_daily_tasks', [])
    
    # Get dynamic weekly tasks
    weekly_tasks = get_user_weekly_tasks(username)
    current_week = get_week_number_for_user(username)
    
    return render_page('daily-task',
                       tasks=weekly_tasks,
                       completed_tasks=completed_tasks,
                       current_week=current_week,
                       user_score=user_progress.get('score', 0))

@app.route('/api/complete-daily-task/<int:task_id>', methods=['POST'])
def complete_daily_task(task_id):
    """Mark daily task as completed and award points"""
    if 'username' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    username = session['username']
    if username not in users_data:
        return jsonify({'error': 'User not found'}), 404
    
    # Get current week's tasks
    weekly_tasks = get_user_weekly_tasks(username)
    if task_id not in weekly_tasks:
        return jsonify({'error': 'Invalid task ID for current week'}), 400
    
    task_data = weekly_tasks[task_id]
    
    if task_id not in users_data[username]['completed_daily_tasks']:
        users_data[username]['completed_daily_tasks'].append(task_id)
        points = task_data.get('points', 50)
        users_data[username]['score'] += points
        save_user_data()
        
        # Store completion in MongoDB
        store_task_completion(username, task_id, task_data)
        
        return jsonify({
            'success': True, 
            'points_earned': points,
            'new_score': users_data[username]['score']
        })
    
    return jsonify({'error': 'Task already completed'}), 400

# NEW: Progress tracking endpoints
@app.route('/api/user-stats')
def get_user_stats():
    """Get comprehensive user statistics from MongoDB"""
    if 'username' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    username = session['username']
    
    if db is None:
        # Fallback to in-memory data
        user_data = users_data.get(username, {})
        return jsonify({
            'total_tasks_completed': len(user_data.get('completed_daily_tasks', [])),
            'total_points': user_data.get('score', 0),
            'current_level': user_data.get('current_level', 1),
            'current_week': get_week_number_for_user(username),
            'categories_completed': {},
            'average_quiz_score': 0,
            'recent_activities': []
        })
    
    try:
        # Get user stats from MongoDB
        stats = db.user_stats.find_one({'user_id': username})
        if not stats:
            return jsonify({
                'total_tasks_completed': 0,
                'total_points': 0,
                'current_level': 1,
                'current_week': get_week_number_for_user(username),
                'categories_completed': {},
                'average_quiz_score': 0,
                'recent_activities': []
            })
        
        # Get recent activities
        recent_tasks = list(db.completed_tasks.find(
            {'user_id': username}
        ).sort('completion_date', -1).limit(5))
        
        recent_activities = []
        for task in recent_tasks:
            recent_activities.append({
                'title': task.get('task_title', ''),
                'category': task.get('task_category', ''),
                'points': task.get('points_earned', 0),
                'quiz_score': task.get('quiz_score', 0),
                'date': task.get('completion_date', datetime.now()).strftime('%Y-%m-%d')
            })
        
        return jsonify({
            'total_tasks_completed': stats.get('total_tasks_completed', 0),
            'total_points': stats.get('total_points', 0),
            'current_level': stats.get('current_level', 1),
            'current_week': stats.get('current_week', 1),
            'categories_completed': stats.get('categories_completed', {}),
            'average_quiz_score': stats.get('average_quiz_score', 0),
            'recent_activities': recent_activities
        })
        
    except Exception as e:
        print(f"Error getting user stats: {e}")
        return jsonify({'error': 'Failed to retrieve stats'}), 500

@app.route('/api/leaderboard')
def get_leaderboard():
    """Get leaderboard with top users"""
    if 'username' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    if db is None:
        # Fallback to in-memory data
        user_scores = [(user, data.get('score', 0)) for user, data in users_data.items()]
        user_scores.sort(key=lambda x: x[1], reverse=True)
        
        leaderboard = []
        for i, (user, score) in enumerate(user_scores[:10]):
            leaderboard.append({
                'rank': i + 1,
                'username': user,
                'total_points': score,
                'level': users_data[user].get('current_level', 1),
                'tasks_completed': len(users_data[user].get('completed_daily_tasks', []))
            })
        
        return jsonify({'leaderboard': leaderboard})
    
    try:
        # Get top users from MongoDB
        top_users = list(db.user_stats.find().sort('total_points', -1).limit(10))
        
        leaderboard = []
        for i, user_stat in enumerate(top_users):
            leaderboard.append({
                'rank': i + 1,
                'username': user_stat.get('user_id', ''),
                'total_points': user_stat.get('total_points', 0),
                'level': user_stat.get('current_level', 1),
                'tasks_completed': user_stat.get('total_tasks_completed', 0),
                'avg_quiz_score': user_stat.get('average_quiz_score', 0)
            })
        
        return jsonify({'leaderboard': leaderboard})
        
    except Exception as e:
        print(f"Error getting leaderboard: {e}")
        return jsonify({'error': 'Failed to retrieve leaderboard'}), 500

@app.route('/level')
def level_page():
    """Render level progression page"""
    if 'username' not in session:
        flash("Please sign in to access levels", "error")
        return redirect(url_for('signin'))
    
    username = session['username']
    user_progress = users_data.get(username, {})
    
    return render_page('level',
                       username=username,
                       user_score=user_progress.get('score', 0),
                       current_level=user_progress.get('current_level', 1))

@app.route('/profile')
def profile():
    """Render user profile page"""
    if 'username' not in session:
        flash("Please sign in to access your profile", "error")
        return redirect(url_for('signin'))
    
    username = session['username']
    user_progress = users_data.get(username, {})
    
    return render_page('profile',
                       username=username,
                       user_data=user_progress)

@app.route('/information')
def information():
    """Render information page"""
    return render_page('information')

# AI-powered learning endpoints (existing functionality)
@app.route('/api/get-topic-notes/<int:task_id>')
def get_topic_notes(task_id):
    """Get AI-generated notes for a specific topic"""
    if 'username' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    username = session['username']
    weekly_tasks = get_user_weekly_tasks(username)
    
    if task_id not in weekly_tasks:
        return jsonify({'error': 'Invalid task ID for current week'}), 400
    
    task = weekly_tasks[task_id]
    topic = task['title']
    
    if model is None:
        # Fallback content when Gemini API is not available
        fallback_notes = {
            "Introduction to AI": """
            # Introduction to Artificial Intelligence
            
            ## What is AI?
            Artificial Intelligence (AI) refers to computer systems that can perform tasks typically requiring human intelligence.
            
            ## Key Concepts:
            - **Machine Learning**: AI systems that learn from data
            - **Neural Networks**: Computing systems inspired by biological neural networks
            - **Algorithms**: Step-by-step procedures for solving problems
            
            ## Applications:
            - Voice assistants (Siri, Alexa)
            - Image recognition
            - Recommendation systems
            - Autonomous vehicles
            """,
            "Programming": """
            # Programming Fundamentals
            
            ## Core Concepts:
            - **Variables**: Store data values
            - **Functions**: Reusable blocks of code
            - **Loops**: Repeat actions
            - **Conditionals**: Make decisions in code
            
            ## Best Practices:
            - Write clean, readable code
            - Use meaningful variable names
            - Comment your code
            - Test your programs
            """
        }
        
        category = task.get('category', 'Programming')
        notes = fallback_notes.get(topic, fallback_notes.get(category, fallback_notes['Programming']))
        
        return jsonify({'notes': notes})
    
    try:
        # Generate AI content
        prompt = f"""
        You are an expert educational content creator. 
        Generate well-structured study notes for the topic: **{topic}**.

        The notes should include:
        1. **Overview** – A concise introduction in 3–4 sentences.
        2. **Key Concepts** – 3–5 critical points with clear explanations.
        3. **Applications/Use Cases** – Real-world scenarios where this topic is applied.
        4. **Important Terms** – A short glossary of essential terms (3–5).

        Format the output in **Markdown** with proper headings, bullet points, and clarity. 
        Keep the content student-friendly, professional, and informative.
        """
        
        response = model.generate_content(prompt)
        return jsonify({'notes': response.text})
        
    except Exception as e:
        print(f"Error generating notes: {e}")
        return jsonify({'notes': 'Error generating notes. Please try again later.'}), 500

@app.route('/api/generate-quiz/<int:task_id>')
def generate_quiz(task_id):
    """Generate quiz questions for a specific topic"""
    if 'username' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    username = session['username']
    weekly_tasks = get_user_weekly_tasks(username)
    
    if task_id not in weekly_tasks:
        return jsonify({'error': 'Invalid task ID for current week'}), 400
    
    task = weekly_tasks[task_id]
    topic = task['title']
    
    if model is None:
        # Fallback questions
        fallback_questions = [
            {
                "question": f"What is the main focus of {topic}?",
                "options": ["Option A", "Option B", "Option C", "Option D"],
                "correct_answer": 0
            },
            {
                "question": f"Which of the following is most important in {topic}?",
                "options": ["Practice", "Theory", "Both", "Neither"],
                "correct_answer": 2
            },
            {
                "question": f"How can {topic} be applied in real-world scenarios?",
                "options": ["Through projects", "In competitions", "For problem-solving", "All of the above"],
                "correct_answer": 3
            }
        ]
        
        return jsonify({'questions': fallback_questions})
    
    try:
        prompt = f"""
        Create 3 multiple-choice quiz questions about: "{topic}"
        
        Format the response as JSON with this structure:
        {{
            "questions": [
                {{
                    "question": "Question text",
                    "options": ["Option A", "Option B", "Option C", "Option D"],
                    "correct_answer": 0
                }}
            ]
        }}
        
        Make sure the questions test understanding of key concepts in {topic}.
        The correct_answer should be the index (0-3) of the correct option.
        """
        
        response = model.generate_content(prompt)
        # Parse the JSON response
        import json
        quiz_data = json.loads(response.text)
        return jsonify(quiz_data)
        
    except Exception as e:
        print(f"Error generating quiz: {e}")
        # Return fallback questions
        fallback_questions = [
            {
                "question": f"What is the main focus of {topic}?",
                "options": ["Option A", "Option B", "Option C", "Option D"],
                "correct_answer": 0
            }
        ]
        return jsonify({'questions': fallback_questions})

@app.route('/api/generate-questions/<int:task_id>', methods=['POST'])
def generate_questions(task_id):
    """Generate quiz questions for a specific topic - frontend compatible endpoint"""
    if 'username' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    username = session['username']
    weekly_tasks = get_user_weekly_tasks(username)
    
    if task_id not in weekly_tasks:
        return jsonify({'error': 'Invalid task ID for current week'}), 400
    
    task = weekly_tasks[task_id]
    topic = task['title']
    
    if model is None:
        # Fallback questions
        fallback_questions = [
            {
                "question": f"What is the main focus of {topic}?",
                "options": ["Option A", "Option B", "Option C", "Option D"],
                "correct_answer": 0
            },
            {
                "question": f"Which of the following is most important in {topic}?",
                "options": ["Practice", "Theory", "Both", "Neither"],
                "correct_answer": 2
            },
            {
                "question": f"How can {topic} be applied in real-world scenarios?",
                "options": ["Through projects", "In competitions", "For problem-solving", "All of the above"],
                "correct_answer": 3
            }
        ]
        
        return jsonify({'success': True, 'questions': fallback_questions})
    
    try:
        prompt = f"""
        Create 3 multiple-choice quiz questions about: "{topic}"
        
        Format the response as JSON with this structure:
        {{
            "questions": [
                {{
                    "question": "Question text",
                    "options": ["Option A", "Option B", "Option C", "Option D"],
                    "correct_answer": 0
                }}
            ]
        }}
        
        Make sure the questions test understanding of key concepts in {topic}.
        The correct_answer should be the index (0-3) of the correct option.
        """
        
        response = model.generate_content(prompt)
        # Parse the JSON response
        import json
        quiz_data = json.loads(response.text)
        quiz_data['success'] = True
        return jsonify(quiz_data)
        
    except Exception as e:
        print(f"Error generating quiz: {e}")
        # Return fallback questions
        fallback_questions = [
            {
                "question": f"What is the main focus of {topic}?",
                "options": ["Option A", "Option B", "Option C", "Option D"],
                "correct_answer": 0
            }
        ]
        return jsonify({'success': True, 'questions': fallback_questions})

@app.route('/api/submit-answers/<int:task_id>', methods=['POST'])
def submit_answers(task_id):
    """Submit quiz answers for a specific task - frontend compatible endpoint"""
    if 'username' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    username = session['username']
    data = request.get_json()
    
    if not data or 'answers' not in data:
        return jsonify({'error': 'Invalid request data'}), 400
    
    user_answers = data['answers']
    questions = data.get('questions', [])
    completion_time = data.get('completion_time', 0)
    
    weekly_tasks = get_user_weekly_tasks(username)
    if task_id not in weekly_tasks:
        return jsonify({'error': 'Invalid task ID for current week'}), 400
    
    # Calculate score based on correct answers
    correct_count = 0
    total_questions = len(user_answers)
    
    if questions:
        for i, answer in enumerate(user_answers):
            if i < len(questions) and answer == questions[i].get('correct_answer', -1):
                correct_count += 1
    else:
        # Fallback scoring if questions not provided
        correct_count = max(1, total_questions // 2)  # Give at least some credit
    
    score = (correct_count / total_questions * 100) if total_questions > 0 else 0
    
    # Store quiz result in MongoDB
    if db is not None:
        try:
            quiz_result = {
                'user_id': username,
                'task_id': task_id,
                'answers': user_answers,
                'score': score,
                'completion_time': completion_time,
                'timestamp': datetime.now().isoformat()
            }
            db.quiz_results.insert_one(quiz_result)
            
            # Also store in completed_tasks for user stats calculation
            task_info = weekly_tasks[task_id]
            completed_task = {
                'user_id': username,
                'task_id': task_id,
                'task_title': task_info['title'],
                'task_category': task_info['category'],
                'points_earned': task_info['points'],
                'quiz_score': score,
                'completion_date': datetime.now().isoformat()
            }
            
            # Use upsert to avoid duplicates
            db.completed_tasks.update_one(
                {'user_id': username, 'task_id': task_id},
                {'$set': completed_task},
                upsert=True
            )
        except Exception as e:
            print(f"Error storing quiz result: {e}")
    
    # Update user progress
    update_user_stats(username)
    
    return jsonify({
        'success': True,
        'score': round(score, 1),
        'correct_answers': correct_count,
        'total_questions': total_questions,
        'completion_time': completion_time
    })

@app.route('/api/submit-quiz-answers', methods=['POST'])
def submit_quiz_answers():
    """Evaluate quiz answers and store results"""
    if 'username' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    username = session['username']
    data = request.get_json()
    
    if not data or 'task_id' not in data or 'answers' not in data:
        return jsonify({'error': 'Invalid request data'}), 400
    
    task_id = data['task_id']
    user_answers = data['answers']
    
    weekly_tasks = get_user_weekly_tasks(username)
    if task_id not in weekly_tasks:
        return jsonify({'error': 'Invalid task ID for current week'}), 400
    
    # For simplicity, we'll calculate score based on user answers
    # In a real implementation, you'd compare against correct answers
    total_questions = len(user_answers)
    score = random.randint(60, 100)  # Simulated score
    
    # Store quiz result in MongoDB
    if db is not None:
        try:
            quiz_result = {
                'user_id': username,
                'task_id': task_id,
                'answers': user_answers,
                'score': score,
                'total_questions': total_questions,
                'timestamp': datetime.now(),
                'week_number': get_week_number_for_user(username)
            }
            
            db.quiz_results.insert_one(quiz_result)
            
            # Update task completion with quiz score
            task_data = weekly_tasks[task_id]
            store_task_completion(username, task_id, task_data, score)
            
        except Exception as e:
            print(f"Error storing quiz result: {e}")
    
    return jsonify({
        'score': score,
        'total_questions': total_questions,
        'message': f"Great job! You scored {score}% on the quiz."
    })


CHATBOT_SYSTEM_PROMPT = """You are SkillBot, the friendly AI learning assistant for Skill Share —
a gamified STEM and AI education platform for students.

Help users with:
- Navigating the site (Home, Daily Tasks, Levels, Profile, Information, Sign In)
- Understanding AI, programming, and their daily learning tasks
- Study tips, concepts, and encouragement

Keep replies concise (2–4 short paragraphs max), clear, and student-friendly.
If asked about account-specific stats and the user is logged in, use the context provided.
Do not make up scores or progress numbers not in the context."""


def chatbot_fallback_reply(message, username=None, user_progress=None):
    """Rule-based replies when Gemini is unavailable."""
    msg = message.lower().strip()
    progress = user_progress or {}

    if any(w in msg for w in ('hello', 'hi', 'hey', 'start')):
        name = f" {username}" if username else ""
        return (
            f"Hello{name}! I'm SkillBot, your learning assistant on Skill Share. "
            "Ask me about daily tasks, levels, AI topics, or how to use the platform."
        )

    if any(w in msg for w in ('sign in', 'signin', 'login', 'register', 'account')):
        return (
            "To sign in, click **Sign In** in the top menu or scroll to the form on the home page. "
            "New users are registered automatically when you submit the form with a new username."
        )

    if any(w in msg for w in ('daily', 'task', 'challenge', 'week')):
        week = progress.get('current_week', 1)
        score = progress.get('score', 0)
        extra = f" You're on week {week} with {score} points." if username else ""
        return (
            "Open **Daily Task** from the menu to see this week's challenges. "
            "Complete tasks to earn points, use **Learn Topic** for study notes, and take quizzes for bonus points."
            + extra
        )

    if any(w in msg for w in ('level', 'leaderboard', 'rank', 'progress')):
        return (
            "Visit **Levels** to see your level progression and the leaderboard. "
            "Earn points from daily tasks to advance through 30 levels."
        )

    if any(w in msg for w in ('profile', 'score', 'point', 'stat')):
        if username:
            return (
                f"Your profile ({username}): **{progress.get('score', 0)}** points, "
                f"level **{progress.get('current_level', 1)}**, "
                f"**{len(progress.get('completed_daily_tasks', []))}** tasks completed. "
                "Open **Profile** for full stats and achievements."
            )
        return "Sign in first, then open **Profile** to view your points, level, and achievements."

    if any(w in msg for w in ('ai', 'artificial', 'machine learning', 'neural', 'python', 'code', 'program')):
        return (
            "Skill Share covers AI basics, programming, and STEM topics through daily tasks. "
            "Pick a task under **Daily Task**, read the AI-generated notes, and try the quiz. "
            "Ask me a specific topic (e.g. 'what is a neural network?') for a short explanation."
        )

    if any(w in msg for w in ('information', 'schedule', 'event', 'hackathon')):
        return (
            "Click **Information** in the menu for the gamified challenges schedule — "
            "daily, weekly, and monthly tasks with dates."
        )

    if any(w in msg for w in ('help', 'what can you', 'how do')):
        return (
            "I can help you navigate Skill Share, explain learning topics, and give study tips. "
            "Try: 'How do daily tasks work?', 'Explain loops in Python', or 'What's my score?' (after sign in)."
        )

    return (
        "I'm running in offline mode (no Gemini API). I can still help with navigation and general STEM questions. "
        "Try asking about daily tasks, levels, sign in, or a programming/AI topic. "
        "For full AI answers, add GEMINI_API_KEY to your .env file."
    )


def build_chat_context():
    username = session.get('username')
    if not username:
        return ""
    progress = users_data.get(username, {})
    week = get_week_number_for_user(username)
    return (
        f"\nLogged-in user: {username}\n"
        f"Score: {progress.get('score', 0)} points\n"
        f"Level: {progress.get('current_level', 1)}\n"
        f"Tasks completed: {len(progress.get('completed_daily_tasks', []))}\n"
        f"Current learning week: {week}\n"
    )


@app.route('/api/chat', methods=['POST'])
def chat():
    """Chatbot endpoint — Gemini when available, rule-based fallback otherwise."""
    data = request.get_json(silent=True) or {}
    message = (data.get('message') or '').strip()
    if not message:
        return jsonify({'error': 'Message is required'}), 400
    if len(message) > 2000:
        return jsonify({'error': 'Message too long (max 2000 characters)'}), 400

    username = session.get('username')
    user_progress = users_data.get(username, {}) if username else {}
    history = data.get('history') or []
    if not isinstance(history, list):
        history = []
    history = history[-10:]

    if model is None:
        reply = chatbot_fallback_reply(message, username, {**user_progress, 'current_week': get_week_number_for_user(username) if username else 1})
        return jsonify({'reply': reply, 'source': 'fallback'})

    try:
        context = build_chat_context()
        prompt_parts = [CHATBOT_SYSTEM_PROMPT + context]
        for item in history:
            role = item.get('role')
            content = (item.get('content') or '').strip()
            if not content:
                continue
            if role == 'user':
                prompt_parts.append(f"User: {content}")
            elif role == 'assistant':
                prompt_parts.append(f"Assistant: {content}")
        prompt_parts.append(f"User: {message}")
        prompt_parts.append("Assistant:")
        prompt = "\n\n".join(prompt_parts)

        response = model.generate_content(prompt)
        reply = (response.text or '').strip() or chatbot_fallback_reply(message, username, user_progress)
        return jsonify({'reply': reply, 'source': 'gemini'})
    except Exception as e:
        print(f"Chat error: {e}")
        reply = chatbot_fallback_reply(message, username, user_progress)
        return jsonify({'reply': reply, 'source': 'fallback'})


# Error handlers
@app.errorhandler(404)
def not_found(error):
    return render_page('home'), 404

@app.errorhandler(500)
def internal_error(error):
    return render_page('home'), 500

if __name__ == '__main__':
    print("\n==================================================")
    print("Skill Share Learning Platform")
    print("==================================================")
    print("Flask app initialized")
    print(f"Gemini AI: {'Configured' if model else 'Disabled'}")
    print(f"MongoDB: {'Connected' if db is not None else 'Disconnected'}")
    print("User data loaded")
    print("==================================================")
    print("Access your app at: http://127.0.0.1:5000")
    print("==================================================")
    app.run(debug=True)