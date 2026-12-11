# AI-Powered Learning Platform Setup Guide

## 🚀 Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Edit the `.env` file with your API keys:

```env
# Required for AI-powered features
GEMINI_API_KEY=your_actual_gemini_api_key_here

# MongoDB Configuration (Optional - defaults to local MongoDB)
MONGODB_CONNECTION_STRING=mongodb://localhost:27017/
# For MongoDB Atlas: mongodb+srv://username:password@cluster.mongodb.net/

# Database name
DATABASE_NAME=skillshare_learning
```

### 3. Get Your Gemini API Key
1. Go to [Google AI Studio](https://makersuite.google.com/app/apikey)
2. Create a new API key
3. Copy the key to your `.env` file

### 4. Setup MongoDB (Choose One)

#### Option A: Local MongoDB (Recommended for testing)
1. Install MongoDB Community Edition from [mongodb.com](https://www.mongodb.com/try/download/community)
2. Start MongoDB service
3. Use default connection string in `.env`

#### Option B: MongoDB Atlas (Cloud)
1. Create free account at [mongodb.com/atlas](https://www.mongodb.com/atlas)
2. Create a cluster
3. Get connection string and update `.env`

### 5. Run the Application
```bash
python app.py
```

Visit: http://127.0.0.1:5000

## 🎓 How to Use the Learning System

### Step 1: Sign In
- Create an account or sign in with existing credentials
- Your progress is automatically saved

### Step 2: Start Learning
1. Go to **Daily Tasks** page
2. Click **🎓 Learn Topic** on any task
3. This opens the AI Learning Assistant

### Step 3: Study with AI
1. **AI Notes**: Read comprehensive, AI-generated notes about the topic
2. **Interactive Quiz**: Test your knowledge with AI-generated questions
3. **Instant Feedback**: Get explanations for correct/incorrect answers
4. **Score Tracking**: Your performance is stored in MongoDB

### Step 4: Complete Tasks
- After studying and taking the quiz, complete the task
- Earn bonus points based on quiz performance:
  - 80%+ score: 20 bonus points
  - 60-79% score: 10 bonus points

## 📊 Data Storage

### What Gets Stored in MongoDB:

#### 1. Quiz Results (`quiz_results` collection)
```json
{
  "username": "user123",
  "task_id": 1,
  "topic": "Introduction to AI",
  "score": 85.5,
  "correct_answers": 2,
  "total_questions": 3,
  "answers": [
    {
      "question_index": 0,
      "user_answer": 1,
      "correct_answer": 1,
      "is_correct": true,
      "explanation": "..."
    }
  ],
  "timestamp": "2025-09-20T...",
  "completion_time": 45000
}
```

#### 2. User Progress (`user_progress` collection)
```json
{
  "username": "user123",
  "quiz_scores": [
    {
      "task_id": 1,
      "topic": "Introduction to AI",
      "score": 85.5,
      "timestamp": "2025-09-20T..."
    }
  ],
  "total_quizzes": 1,
  "total_score": 85.5
}
```

#### 3. User Interactions (`user_interactions` collection)
```json
{
  "username": "user123",
  "task_id": 1,
  "topic": "Introduction to AI",
  "action": "viewed_notes",
  "timestamp": "2025-09-20T...",
  "notes_length": 1250
}
```

## 🛠️ API Endpoints

### Learning System APIs:
- `GET /api/get-topic-notes/<task_id>` - Get AI-generated notes
- `POST /api/generate-questions/<task_id>` - Generate quiz questions
- `POST /api/submit-answers/<task_id>` - Submit quiz answers
- `GET /api/user-statistics` - Get user learning statistics

## 🔧 Configuration Options

### Fallback Mode
If Gemini API is not configured, the system uses pre-written content:
- Static educational notes for each topic
- Predefined quiz questions
- Full functionality without AI features

### MongoDB Optional
If MongoDB is not available:
- User data stored in local JSON file
- Quiz results won't persist between sessions
- Basic functionality still works

## 🎯 Features

### ✅ Implemented Features:
1. **AI-Powered Content Generation**
   - Dynamic educational notes using Gemini 2.0 Flash
   - Contextual quiz questions
   - Personalized explanations

2. **Interactive Learning Experience**
   - Modal popup interface
   - Step-by-step learning flow
   - Progress tracking

3. **Comprehensive Quiz System**
   - Multiple-choice questions
   - Instant feedback
   - Detailed explanations
   - Performance scoring

4. **Data Persistence**
   - MongoDB integration
   - User progress tracking
   - Quiz result storage
   - Statistics dashboard

5. **Responsive Design**
   - Mobile-friendly interface
   - Modern UI/UX
   - Smooth animations

### 🚀 Next Steps for Enhancement:
1. Add more learning topics
2. Implement adaptive difficulty
3. Create learning paths
4. Add collaboration features
5. Build analytics dashboard

## 🐛 Troubleshooting

### Common Issues:

1. **"Module not found" error**
   ```bash
   pip install -r requirements.txt
   ```

2. **MongoDB connection issues**
   - Check if MongoDB service is running
   - Verify connection string in `.env`
   - Use MongoDB Compass to test connection

3. **Gemini API errors**
   - Verify API key in `.env`
   - Check API quotas and limits
   - Ensure API key has proper permissions

4. **No quiz questions generated**
   - Check Gemini API configuration
   - System will fall back to predefined questions

## 📈 Monitoring

Check the terminal output for system status:
- ✅ Flask app initialized
- ✅ Gemini AI: Configured/Not configured
- ✅ MongoDB: Connected/Not connected
- ✅ User data loaded

The system provides detailed logging for debugging and monitoring user interactions.