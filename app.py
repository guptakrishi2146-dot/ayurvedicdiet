from flask import Flask, jsonify, request, render_template_string, session
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import os
import json
import hashlib

# Initialize Flask app
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///ayurvedic_diet.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'dev-secret-key-change-in-production'
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = False

# Initialize extensions
db = SQLAlchemy(app)
CORS(app, supports_credentials=True)

# Database Models
class Patient(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    gender = db.Column(db.String(10), nullable=False)
    dosha_type = db.Column(db.String(20))  # Vata, Pitta, Kapha
    dietary_preference = db.Column(db.String(20))  # Veg, Non-veg, Vegan
    meal_frequency = db.Column(db.Integer, default=3)
    water_intake = db.Column(db.Float, default=2.0)  # Liters per day
    bowel_movement = db.Column(db.String(20))  # Normal, Constipated, Loose
    health_conditions = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    diet_charts = db.relationship('DietChart', backref='patient', lazy=True)

class Food(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    category = db.Column(db.String(50))  # Grains, Vegetables, Fruits, Dairy, etc.
    calories = db.Column(db.Float)
    protein = db.Column(db.Float)  # grams
    carbs = db.Column(db.Float)  # grams
    fat = db.Column(db.Float)  # grams
    fiber = db.Column(db.Float)  # grams
    
    # Ayurvedic properties
    taste = db.Column(db.String(50))  # Sweet, Sour, Salty, Pungent, Bitter, Astringent
    potency = db.Column(db.String(10))  # Hot or Cold
    digestibility = db.Column(db.String(20))  # Easy, Moderate, Difficult
    dosha_effect = db.Column(db.String(100))  # JSON string: {"vata": "+", "pitta": "-", "kapha": "0"}
    season = db.Column(db.String(50))  # Best season to consume
    
class DietChart(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    chart_data = db.Column(db.Text)  # JSON string containing the diet plan
    total_calories = db.Column(db.Float)
    notes = db.Column(db.Text)

class Recipe(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    ingredients = db.Column(db.Text)  # JSON string of ingredients list
    preparation = db.Column(db.Text)
    cooking_time = db.Column(db.Integer)  # minutes
    servings = db.Column(db.Integer)
    dosha_balance = db.Column(db.String(50))  # Which doshas it balances
    meal_type = db.Column(db.String(20))  # Breakfast, Lunch, Dinner, Snack

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    user_type = db.Column(db.String(20), nullable=False)  # 'doctor' or 'patient'
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)

# API Routes

@app.route('/')
def home():
    return jsonify({
        "message": "Ayurvedic Diet Management System API",
        "version": "1.0.0 MVP",
        "endpoints": {
            "auth": "/api/auth",
            "patients": "/api/patients",
            "foods": "/api/foods",
            "diet_charts": "/api/diet-charts",
            "recipes": "/api/recipes"
        }
    })

# Authentication Routes
@app.route('/api/auth/signup', methods=['POST'])
def signup():
    data = request.json
    
    # Check if user exists
    if User.query.filter_by(email=data['email']).first():
        return jsonify({'error': 'Email already registered'}), 400
    
    # Hash password
    password_hash = hashlib.sha256(data['password'].encode()).hexdigest()
    
    # Create user
    user = User(
        email=data['email'],
        password_hash=password_hash,
        user_type=data['user_type'],
        name=data['name'],
        phone=data.get('phone', '')
    )
    
    db.session.add(user)
    db.session.commit()
    
    return jsonify({'message': 'User registered successfully', 'user_id': user.id}), 201

@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.json
    
    # Find user
    user = User.query.filter_by(email=data['email']).first()
    
    if not user:
        return jsonify({'error': 'Invalid email or password'}), 401
    
    # Check password
    password_hash = hashlib.sha256(data['password'].encode()).hexdigest()
    
    if user.password_hash != password_hash:
        return jsonify({'error': 'Invalid email or password'}), 401
    
    # Set session
    session['user_id'] = user.id
    session['user_type'] = user.user_type
    
    return jsonify({
        'message': 'Login successful',
        'user': {
            'id': user.id,
            'name': user.name,
            'email': user.email,
            'user_type': user.user_type
        }
    }), 200

@app.route('/api/auth/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'message': 'Logged out successfully'}), 200

@app.route('/api/auth/status', methods=['GET'])
def auth_status():
    if 'user_id' in session:
        user = User.query.get(session['user_id'])
        return jsonify({
            'authenticated': True,
            'user': {
                'id': user.id,
                'name': user.name,
                'email': user.email,
                'user_type': user.user_type
            }
        })
    return jsonify({'authenticated': False}), 401

# Patient Management
@app.route('/api/patients', methods=['GET', 'POST'])
def manage_patients():
    if request.method == 'GET':
        # Temporarily disable session check for testing
        # Check if user is logged in
        # if 'user_id' not in session:
        #     return jsonify({'error': 'Authentication required'}), 401
        
        # If patient, only show their own data
        if False:  # session.get('user_type') == 'patient':
            user = User.query.get(session['user_id'])
            # Find patient record linked to this user (by email match)
            patient = Patient.query.filter_by(name=user.name).first()
            if patient:
                return jsonify([{
                    'id': patient.id,
                    'name': patient.name,
                    'age': patient.age,
                    'gender': patient.gender,
                    'dosha_type': patient.dosha_type,
                    'dietary_preference': patient.dietary_preference
                }])
            return jsonify([])
        
        # If doctor, show all patients
        patients = Patient.query.all()
        return jsonify([{
            'id': p.id,
            'name': p.name,
            'age': p.age,
            'gender': p.gender,
            'dosha_type': p.dosha_type,
            'dietary_preference': p.dietary_preference
        } for p in patients])
    
    elif request.method == 'POST':
        # Temporarily disable session check for testing
        # Only doctors can add patients
        # if session.get('user_type') != 'doctor':
        #     return jsonify({'error': 'Access denied. Only doctors can add patients.'}), 403
        
        data = request.json
        patient = Patient(
            name=data['name'],
            age=data['age'],
            gender=data['gender'],
            dosha_type=data.get('dosha_type', ''),
            dietary_preference=data.get('dietary_preference', 'Veg'),
            meal_frequency=data.get('meal_frequency', 3),
            water_intake=data.get('water_intake', 2.0),
            bowel_movement=data.get('bowel_movement', 'Normal'),
            health_conditions=data.get('health_conditions', '')
        )
        db.session.add(patient)
        db.session.commit()
        return jsonify({'message': 'Patient created', 'id': patient.id}), 201

@app.route('/api/patients/<int:patient_id>', methods=['GET', 'PUT', 'DELETE'])
def patient_detail(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    
    if request.method == 'GET':
        return jsonify({
            'id': patient.id,
            'name': patient.name,
            'age': patient.age,
            'gender': patient.gender,
            'dosha_type': patient.dosha_type,
            'dietary_preference': patient.dietary_preference,
            'meal_frequency': patient.meal_frequency,
            'water_intake': patient.water_intake,
            'bowel_movement': patient.bowel_movement,
            'health_conditions': patient.health_conditions
        })
    
    elif request.method == 'PUT':
        data = request.json
        patient.name = data.get('name', patient.name)
        patient.age = data.get('age', patient.age)
        patient.gender = data.get('gender', patient.gender)
        patient.dosha_type = data.get('dosha_type', patient.dosha_type)
        patient.dietary_preference = data.get('dietary_preference', patient.dietary_preference)
        patient.meal_frequency = data.get('meal_frequency', patient.meal_frequency)
        patient.water_intake = data.get('water_intake', patient.water_intake)
        patient.bowel_movement = data.get('bowel_movement', patient.bowel_movement)
        patient.health_conditions = data.get('health_conditions', patient.health_conditions)
        db.session.commit()
        return jsonify({'message': 'Patient updated'})
    
    elif request.method == 'DELETE':
        db.session.delete(patient)
        db.session.commit()
        return jsonify({'message': 'Patient deleted'})

# Food Database
@app.route('/api/foods', methods=['GET', 'POST'])
def manage_foods():
    if request.method == 'GET':
        # Filter parameters
        category = request.args.get('category')
        potency = request.args.get('potency')
        taste = request.args.get('taste')
        
        query = Food.query
        if category:
            query = query.filter_by(category=category)
        if potency:
            query = query.filter_by(potency=potency)
        if taste:
            query = query.filter(Food.taste.contains(taste))
        
        foods = query.all()
        return jsonify([{
            'id': f.id,
            'name': f.name,
            'category': f.category,
            'calories': f.calories,
            'protein': f.protein,
            'carbs': f.carbs,
            'fat': f.fat,
            'fiber': f.fiber,
            'taste': f.taste,
            'potency': f.potency,
            'digestibility': f.digestibility,
            'dosha_effect': json.loads(f.dosha_effect) if f.dosha_effect else {},
            'season': f.season
        } for f in foods])
    
    elif request.method == 'POST':
        data = request.json
        food = Food(
            name=data['name'],
            category=data.get('category', ''),
            calories=data.get('calories', 0),
            protein=data.get('protein', 0),
            carbs=data.get('carbs', 0),
            fat=data.get('fat', 0),
            fiber=data.get('fiber', 0),
            taste=data.get('taste', ''),
            potency=data.get('potency', ''),
            digestibility=data.get('digestibility', 'Moderate'),
            dosha_effect=json.dumps(data.get('dosha_effect', {})),
            season=data.get('season', 'All')
        )
        db.session.add(food)
        db.session.commit()
        return jsonify({'message': 'Food item added', 'id': food.id}), 201

# Diet Chart Generation
@app.route('/api/diet-charts/generate', methods=['POST'])
def generate_diet_chart():
    # Temporarily disable session check for testing
    # Only doctors can generate diet charts
    # if session.get('user_type') != 'doctor':
    #     return jsonify({'error': 'Access denied. Only doctors can generate diet charts.'}), 403
    
    data = request.json
    patient_id = data['patient_id']
    patient = Patient.query.get_or_404(patient_id)
    
    # Simple diet chart generation logic based on Ayurvedic principles
    diet_plan = generate_ayurvedic_diet_plan(patient)
    
    # Save diet chart
    diet_chart = DietChart(
        patient_id=patient_id,
        chart_data=json.dumps(diet_plan),
        total_calories=calculate_total_calories(diet_plan),
        notes=f"Generated for {patient.dosha_type} constitution"
    )
    db.session.add(diet_chart)
    db.session.commit()
    
    return jsonify({
        'message': 'Diet chart generated',
        'chart_id': diet_chart.id,
        'diet_plan': diet_plan
    }), 201

@app.route('/api/diet-charts/<int:chart_id>', methods=['GET'])
def get_diet_chart(chart_id):
    chart = DietChart.query.get_or_404(chart_id)
    return jsonify({
        'id': chart.id,
        'patient_id': chart.patient_id,
        'created_at': chart.created_at.isoformat(),
        'chart_data': json.loads(chart.chart_data),
        'total_calories': chart.total_calories,
        'notes': chart.notes
    })

# Recipe Management
@app.route('/api/recipes', methods=['GET', 'POST'])
def manage_recipes():
    if request.method == 'GET':
        recipes = Recipe.query.all()
        return jsonify([{
            'id': r.id,
            'name': r.name,
            'ingredients': json.loads(r.ingredients) if r.ingredients else [],
            'preparation': r.preparation,
            'cooking_time': r.cooking_time,
            'servings': r.servings,
            'dosha_balance': r.dosha_balance,
            'meal_type': r.meal_type
        } for r in recipes])
    
    elif request.method == 'POST':
        data = request.json
        recipe = Recipe(
            name=data['name'],
            ingredients=json.dumps(data.get('ingredients', [])),
            preparation=data.get('preparation', ''),
            cooking_time=data.get('cooking_time', 30),
            servings=data.get('servings', 2),
            dosha_balance=data.get('dosha_balance', ''),
            meal_type=data.get('meal_type', '')
        )
        db.session.add(recipe)
        db.session.commit()
        return jsonify({'message': 'Recipe added', 'id': recipe.id}), 201

# Helper Functions
def generate_ayurvedic_diet_plan(patient):
    """Generate a simple Ayurvedic diet plan based on patient's dosha and preferences"""
    
    # Get appropriate foods based on dosha
    if patient.dosha_type == 'Vata':
        preferred_tastes = ['Sweet', 'Sour', 'Salty']
        preferred_potency = 'Hot'
    elif patient.dosha_type == 'Pitta':
        preferred_tastes = ['Sweet', 'Bitter', 'Astringent']
        preferred_potency = 'Cold'
    elif patient.dosha_type == 'Kapha':
        preferred_tastes = ['Pungent', 'Bitter', 'Astringent']
        preferred_potency = 'Hot'
    else:
        preferred_tastes = ['Sweet', 'Sour', 'Salty', 'Pungent', 'Bitter', 'Astringent']
        preferred_potency = None
    
    # Query foods based on preferences
    query = Food.query
    if patient.dietary_preference == 'Veg':
        query = query.filter(Food.category != 'Meat')
    
    foods = query.all()
    
    # Create a simple meal plan
    meal_plan = {
        'breakfast': [],
        'lunch': [],
        'dinner': [],
        'snacks': []
    }
    
    # Add sample foods to each meal (simplified logic)
    for food in foods[:3]:
        meal_plan['breakfast'].append({
            'food': food.name,
            'quantity': '1 serving',
            'calories': food.calories
        })
    
    for food in foods[3:6]:
        meal_plan['lunch'].append({
            'food': food.name,
            'quantity': '1 serving',
            'calories': food.calories
        })
    
    for food in foods[6:9]:
        meal_plan['dinner'].append({
            'food': food.name,
            'quantity': '1 serving',
            'calories': food.calories
        })
    
    return meal_plan

def calculate_total_calories(diet_plan):
    """Calculate total calories from diet plan"""
    total = 0
    for meal, items in diet_plan.items():
        for item in items:
            total += item.get('calories', 0)
    return total

# Database initialization
def init_db():
    """Initialize database with sample data"""
    db.create_all()
    
    # Check if data already exists
    if Food.query.first():
        return
    
    # Add comprehensive Ayurvedic foods database
    sample_foods = [
        # Grains
        {'name': 'Basmati Rice', 'category': 'Grains', 'calories': 130, 'protein': 2.7, 'carbs': 28, 'fat': 0.3, 'fiber': 0.4, 'taste': 'Sweet', 'potency': 'Cold', 'digestibility': 'Easy', 'dosha_effect': {'vata': '-', 'pitta': '-', 'kapha': '+'}, 'season': 'All'},
        {'name': 'Quinoa', 'category': 'Grains', 'calories': 120, 'protein': 4.4, 'carbs': 22, 'fat': 1.9, 'fiber': 2.8, 'taste': 'Sweet, Astringent', 'potency': 'Hot', 'digestibility': 'Moderate', 'dosha_effect': {'vata': '-', 'pitta': '0', 'kapha': '-'}, 'season': 'Winter'},
        {'name': 'Barley', 'category': 'Grains', 'calories': 123, 'protein': 2.3, 'carbs': 28, 'fat': 0.4, 'fiber': 6, 'taste': 'Sweet, Astringent', 'potency': 'Cold', 'digestibility': 'Moderate', 'dosha_effect': {'vata': '+', 'pitta': '-', 'kapha': '-'}, 'season': 'Summer'},
        {'name': 'Oats', 'category': 'Grains', 'calories': 68, 'protein': 2.4, 'carbs': 12, 'fat': 1.4, 'fiber': 1.7, 'taste': 'Sweet', 'potency': 'Hot', 'digestibility': 'Easy', 'dosha_effect': {'vata': '-', 'pitta': '0', 'kapha': '0'}, 'season': 'Winter'},
        
        # Legumes
        {'name': 'Moong Dal', 'category': 'Legumes', 'calories': 104, 'protein': 7, 'carbs': 19, 'fat': 0.4, 'fiber': 8, 'taste': 'Sweet, Astringent', 'potency': 'Cold', 'digestibility': 'Easy', 'dosha_effect': {'vata': '0', 'pitta': '-', 'kapha': '-'}, 'season': 'Summer'},
        {'name': 'Masoor Dal', 'category': 'Legumes', 'calories': 116, 'protein': 9, 'carbs': 20, 'fat': 0.4, 'fiber': 8, 'taste': 'Sweet, Astringent', 'potency': 'Hot', 'digestibility': 'Moderate', 'dosha_effect': {'vata': '0', 'pitta': '+', 'kapha': '-'}, 'season': 'Winter'},
        {'name': 'Chana Dal', 'category': 'Legumes', 'calories': 104, 'protein': 8.9, 'carbs': 17, 'fat': 0.6, 'fiber': 4.9, 'taste': 'Sweet, Astringent', 'potency': 'Hot', 'digestibility': 'Moderate', 'dosha_effect': {'vata': '+', 'pitta': '0', 'kapha': '-'}, 'season': 'Winter'},
        {'name': 'Toor Dal', 'category': 'Legumes', 'calories': 118, 'protein': 8.2, 'carbs': 17, 'fat': 1.5, 'fiber': 5.1, 'taste': 'Sweet, Astringent', 'potency': 'Hot', 'digestibility': 'Moderate', 'dosha_effect': {'vata': '0', 'pitta': '0', 'kapha': '-'}, 'season': 'All'},
        
        # Vegetables
        {'name': 'Spinach', 'category': 'Vegetables', 'calories': 23, 'protein': 2.9, 'carbs': 3.6, 'fat': 0.4, 'fiber': 2.2, 'taste': 'Bitter', 'potency': 'Cold', 'digestibility': 'Moderate', 'dosha_effect': {'vata': '+', 'pitta': '-', 'kapha': '-'}, 'season': 'Winter'},
        {'name': 'Bottle Gourd', 'category': 'Vegetables', 'calories': 14, 'protein': 0.6, 'carbs': 3.4, 'fat': 0.02, 'fiber': 0.5, 'taste': 'Sweet', 'potency': 'Cold', 'digestibility': 'Easy', 'dosha_effect': {'vata': '-', 'pitta': '-', 'kapha': '0'}, 'season': 'Summer'},
        {'name': 'Bitter Gourd', 'category': 'Vegetables', 'calories': 17, 'protein': 1, 'carbs': 3.7, 'fat': 0.17, 'fiber': 2.8, 'taste': 'Bitter', 'potency': 'Cold', 'digestibility': 'Moderate', 'dosha_effect': {'vata': '+', 'pitta': '-', 'kapha': '-'}, 'season': 'Summer'},
        {'name': 'Okra', 'category': 'Vegetables', 'calories': 33, 'protein': 1.9, 'carbs': 7.5, 'fat': 0.2, 'fiber': 3.2, 'taste': 'Sweet', 'potency': 'Hot', 'digestibility': 'Moderate', 'dosha_effect': {'vata': '-', 'pitta': '0', 'kapha': '0'}, 'season': 'Summer'},
        {'name': 'Carrot', 'category': 'Vegetables', 'calories': 41, 'protein': 0.9, 'carbs': 9.6, 'fat': 0.2, 'fiber': 2.8, 'taste': 'Sweet', 'potency': 'Hot', 'digestibility': 'Easy', 'dosha_effect': {'vata': '-', 'pitta': '0', 'kapha': '0'}, 'season': 'Winter'},
        {'name': 'Beetroot', 'category': 'Vegetables', 'calories': 43, 'protein': 1.6, 'carbs': 9.6, 'fat': 0.2, 'fiber': 2.8, 'taste': 'Sweet', 'potency': 'Hot', 'digestibility': 'Moderate', 'dosha_effect': {'vata': '-', 'pitta': '0', 'kapha': '0'}, 'season': 'Winter'},
        
        # Fruits
        {'name': 'Banana', 'category': 'Fruits', 'calories': 89, 'protein': 1.1, 'carbs': 23, 'fat': 0.3, 'fiber': 2.6, 'taste': 'Sweet', 'potency': 'Cold', 'digestibility': 'Moderate', 'dosha_effect': {'vata': '-', 'pitta': '-', 'kapha': '+'}, 'season': 'All'},
        {'name': 'Mango', 'category': 'Fruits', 'calories': 60, 'protein': 0.8, 'carbs': 15, 'fat': 0.4, 'fiber': 1.6, 'taste': 'Sweet', 'potency': 'Hot', 'digestibility': 'Moderate', 'dosha_effect': {'vata': '-', 'pitta': '+', 'kapha': '+'}, 'season': 'Summer'},
        {'name': 'Apple', 'category': 'Fruits', 'calories': 52, 'protein': 0.3, 'carbs': 14, 'fat': 0.2, 'fiber': 2.4, 'taste': 'Sweet, Astringent', 'potency': 'Cold', 'digestibility': 'Easy', 'dosha_effect': {'vata': '0', 'pitta': '-', 'kapha': '0'}, 'season': 'All'},
        {'name': 'Pomegranate', 'category': 'Fruits', 'calories': 83, 'protein': 1.7, 'carbs': 19, 'fat': 1.2, 'fiber': 4, 'taste': 'Sweet, Astringent', 'potency': 'Cold', 'digestibility': 'Easy', 'dosha_effect': {'vata': '0', 'pitta': '-', 'kapha': '-'}, 'season': 'Winter'},
        {'name': 'Grapes', 'category': 'Fruits', 'calories': 62, 'protein': 0.6, 'carbs': 16, 'fat': 0.2, 'fiber': 0.9, 'taste': 'Sweet', 'potency': 'Cold', 'digestibility': 'Easy', 'dosha_effect': {'vata': '-', 'pitta': '-', 'kapha': '+'}, 'season': 'Summer'},
        
        # Spices
        {'name': 'Ginger', 'category': 'Spices', 'calories': 5, 'protein': 0.1, 'carbs': 1, 'fat': 0, 'fiber': 0.1, 'taste': 'Pungent', 'potency': 'Hot', 'digestibility': 'Easy', 'dosha_effect': {'vata': '-', 'pitta': '+', 'kapha': '-'}, 'season': 'Winter'},
        {'name': 'Turmeric', 'category': 'Spices', 'calories': 9, 'protein': 0.3, 'carbs': 2, 'fat': 0.1, 'fiber': 0.5, 'taste': 'Bitter, Pungent', 'potency': 'Hot', 'digestibility': 'Easy', 'dosha_effect': {'vata': '0', 'pitta': '+', 'kapha': '-'}, 'season': 'All'},
        {'name': 'Cumin Seeds', 'category': 'Spices', 'calories': 8, 'protein': 0.4, 'carbs': 0.9, 'fat': 0.5, 'fiber': 0.2, 'taste': 'Pungent, Bitter', 'potency': 'Hot', 'digestibility': 'Easy', 'dosha_effect': {'vata': '-', 'pitta': '0', 'kapha': '-'}, 'season': 'All'},
        {'name': 'Coriander Seeds', 'category': 'Spices', 'calories': 5, 'protein': 0.2, 'carbs': 0.9, 'fat': 0.3, 'fiber': 0.8, 'taste': 'Pungent, Bitter', 'potency': 'Cold', 'digestibility': 'Easy', 'dosha_effect': {'vata': '0', 'pitta': '-', 'kapha': '0'}, 'season': 'All'},
        {'name': 'Cardamom', 'category': 'Spices', 'calories': 7, 'protein': 0.2, 'carbs': 1.4, 'fat': 0.1, 'fiber': 0.6, 'taste': 'Pungent, Sweet', 'potency': 'Hot', 'digestibility': 'Easy', 'dosha_effect': {'vata': '-', 'pitta': '0', 'kapha': '-'}, 'season': 'All'},
        {'name': 'Cinnamon', 'category': 'Spices', 'calories': 6, 'protein': 0.1, 'carbs': 2.1, 'fat': 0.03, 'fiber': 1.4, 'taste': 'Pungent, Sweet', 'potency': 'Hot', 'digestibility': 'Easy', 'dosha_effect': {'vata': '-', 'pitta': '+', 'kapha': '-'}, 'season': 'Winter'},
        {'name': 'Fennel Seeds', 'category': 'Spices', 'calories': 7, 'protein': 0.2, 'carbs': 1, 'fat': 0.3, 'fiber': 0.4, 'taste': 'Sweet, Pungent', 'potency': 'Cold', 'digestibility': 'Easy', 'dosha_effect': {'vata': '-', 'pitta': '-', 'kapha': '0'}, 'season': 'All'},
        
        # Dairy
        {'name': 'Ghee', 'category': 'Dairy', 'calories': 112, 'protein': 0, 'carbs': 0, 'fat': 12.7, 'fiber': 0, 'taste': 'Sweet', 'potency': 'Cold', 'digestibility': 'Easy', 'dosha_effect': {'vata': '-', 'pitta': '-', 'kapha': '+'}, 'season': 'All'},
        {'name': 'Milk', 'category': 'Dairy', 'calories': 42, 'protein': 3.4, 'carbs': 5, 'fat': 1, 'fiber': 0, 'taste': 'Sweet', 'potency': 'Cold', 'digestibility': 'Moderate', 'dosha_effect': {'vata': '-', 'pitta': '-', 'kapha': '+'}, 'season': 'All'},
        {'name': 'Yogurt', 'category': 'Dairy', 'calories': 59, 'protein': 10, 'carbs': 3.6, 'fat': 0.4, 'fiber': 0, 'taste': 'Sweet, Sour', 'potency': 'Hot', 'digestibility': 'Moderate', 'dosha_effect': {'vata': '0', 'pitta': '+', 'kapha': '+'}, 'season': 'Winter'},
        
        # Nuts & Seeds
        {'name': 'Almonds', 'category': 'Nuts', 'calories': 164, 'protein': 6, 'carbs': 6, 'fat': 14, 'fiber': 3.5, 'taste': 'Sweet', 'potency': 'Hot', 'digestibility': 'Difficult', 'dosha_effect': {'vata': '-', 'pitta': '+', 'kapha': '+'}, 'season': 'Winter'},
        {'name': 'Walnuts', 'category': 'Nuts', 'calories': 185, 'protein': 4.3, 'carbs': 3.9, 'fat': 18.5, 'fiber': 1.9, 'taste': 'Sweet, Astringent', 'potency': 'Hot', 'digestibility': 'Difficult', 'dosha_effect': {'vata': '-', 'pitta': '+', 'kapha': '+'}, 'season': 'Winter'},
        {'name': 'Sesame Seeds', 'category': 'Seeds', 'calories': 160, 'protein': 5, 'carbs': 7, 'fat': 14, 'fiber': 4, 'taste': 'Sweet, Bitter', 'potency': 'Hot', 'digestibility': 'Moderate', 'dosha_effect': {'vata': '-', 'pitta': '+', 'kapha': '0'}, 'season': 'Winter'},
        
        # Beverages
        {'name': 'Coconut Water', 'category': 'Beverages', 'calories': 19, 'protein': 0.7, 'carbs': 3.7, 'fat': 0.2, 'fiber': 1.1, 'taste': 'Sweet', 'potency': 'Cold', 'digestibility': 'Easy', 'dosha_effect': {'vata': '0', 'pitta': '-', 'kapha': '0'}, 'season': 'Summer'},
        {'name': 'Buttermilk', 'category': 'Beverages', 'calories': 40, 'protein': 3.3, 'carbs': 4.8, 'fat': 0.9, 'fiber': 0, 'taste': 'Sour, Astringent', 'potency': 'Hot', 'digestibility': 'Easy', 'dosha_effect': {'vata': '0', 'pitta': '0', 'kapha': '-'}, 'season': 'Summer'},
        {'name': 'Green Tea', 'category': 'Beverages', 'calories': 2, 'protein': 0.2, 'carbs': 0, 'fat': 0, 'fiber': 0, 'taste': 'Bitter, Astringent', 'potency': 'Cold', 'digestibility': 'Easy', 'dosha_effect': {'vata': '+', 'pitta': '-', 'kapha': '-'}, 'season': 'All'}
    ]
    
    for food_data in sample_foods:
        food = Food(
            name=food_data['name'],
            category=food_data['category'],
            calories=food_data['calories'],
            protein=food_data['protein'],
            carbs=food_data['carbs'],
            fat=food_data['fat'],
            fiber=food_data['fiber'],
            taste=food_data['taste'],
            potency=food_data['potency'],
            digestibility=food_data['digestibility'],
            dosha_effect=json.dumps(food_data['dosha_effect']),
            season=food_data['season']
        )
        db.session.add(food)
    
    # Add comprehensive Ayurvedic recipes
    sample_recipes = [
        {
            'name': 'Khichdi',
            'ingredients': ['Basmati Rice', 'Moong Dal', 'Ghee', 'Cumin Seeds', 'Turmeric', 'Ginger', 'Salt'],
            'preparation': 'Wash rice and dal. Heat ghee, add cumin and ginger. Add rice, dal, turmeric, salt and water. Cook until soft.',
            'cooking_time': 30,
            'servings': 4,
            'dosha_balance': 'Tridosha',
            'meal_type': 'Lunch'
        },
        {
            'name': 'Golden Milk (Haldi Doodh)',
            'ingredients': ['Milk', 'Turmeric', 'Ginger', 'Cardamom', 'Cinnamon', 'Honey'],
            'preparation': 'Heat milk with turmeric, ginger, cardamom and cinnamon. Simmer for 5 minutes. Add honey when warm.',
            'cooking_time': 10,
            'servings': 1,
            'dosha_balance': 'Vata, Kapha',
            'meal_type': 'Beverage'
        },
        {
            'name': 'Triphala Churna Tea',
            'ingredients': ['Triphala Powder', 'Hot Water', 'Honey'],
            'preparation': 'Mix 1 tsp triphala powder in hot water. Let it steep for 10 minutes. Add honey if desired.',
            'cooking_time': 15,
            'servings': 1,
            'dosha_balance': 'Tridosha',
            'meal_type': 'Beverage'
        },
        {
            'name': 'Ayurvedic Vegetable Soup',
            'ingredients': ['Bottle Gourd', 'Carrot', 'Spinach', 'Ginger', 'Turmeric', 'Cumin Seeds', 'Ghee', 'Salt'],
            'preparation': 'Chop vegetables. Heat ghee, add cumin and ginger. Add vegetables, turmeric, salt and water. Cook until tender.',
            'cooking_time': 25,
            'servings': 3,
            'dosha_balance': 'Vata, Pitta',
            'meal_type': 'Dinner'
        },
        {
            'name': 'Spiced Buttermilk (Chaas)',
            'ingredients': ['Yogurt', 'Water', 'Cumin Seeds', 'Ginger', 'Coriander Seeds', 'Salt', 'Mint'],
            'preparation': 'Blend yogurt with water. Roast and grind cumin and coriander. Mix with ginger, salt and mint.',
            'cooking_time': 10,
            'servings': 2,
            'dosha_balance': 'Pitta, Kapha',
            'meal_type': 'Beverage'
        },
        {
            'name': 'Oats Porridge with Ghee',
            'ingredients': ['Oats', 'Milk', 'Ghee', 'Cardamom', 'Almonds', 'Honey'],
            'preparation': 'Cook oats in milk. Add ghee, cardamom and chopped almonds. Sweeten with honey.',
            'cooking_time': 15,
            'servings': 2,
            'dosha_balance': 'Vata',
            'meal_type': 'Breakfast'
        },
        {
            'name': 'Ginger-Lemon Tea',
            'ingredients': ['Fresh Ginger', 'Lemon Juice', 'Honey', 'Hot Water'],
            'preparation': 'Boil ginger in water for 5 minutes. Add lemon juice and honey. Strain and serve hot.',
            'cooking_time': 10,
            'servings': 1,
            'dosha_balance': 'Vata, Kapha',
            'meal_type': 'Beverage'
        },
        {
            'name': 'Quinoa Upma',
            'ingredients': ['Quinoa', 'Ghee', 'Cumin Seeds', 'Ginger', 'Carrot', 'Turmeric', 'Salt', 'Coriander'],
            'preparation': 'Roast quinoa. Heat ghee, add cumin and ginger. Add vegetables, quinoa, turmeric, salt and water. Cook covered.',
            'cooking_time': 20,
            'servings': 3,
            'dosha_balance': 'Vata, Kapha',
            'meal_type': 'Breakfast'
        },
        {
            'name': 'Fennel Seed Tea',
            'ingredients': ['Fennel Seeds', 'Hot Water', 'Honey'],
            'preparation': 'Crush fennel seeds lightly. Steep in hot water for 10 minutes. Strain and add honey.',
            'cooking_time': 15,
            'servings': 1,
            'dosha_balance': 'Vata, Pitta',
            'meal_type': 'Beverage'
        },
        {
            'name': 'Ayurvedic Dal Tadka',
            'ingredients': ['Toor Dal', 'Turmeric', 'Ghee', 'Cumin Seeds', 'Ginger', 'Coriander Seeds', 'Salt'],
            'preparation': 'Cook dal with turmeric. Heat ghee, add cumin, coriander and ginger. Pour over cooked dal.',
            'cooking_time': 25,
            'servings': 4,
            'dosha_balance': 'Tridosha',
            'meal_type': 'Lunch'
        }
    ]
    
    for recipe_data in sample_recipes:
        recipe = Recipe(
            name=recipe_data['name'],
            ingredients=json.dumps(recipe_data['ingredients']),
            preparation=recipe_data['preparation'],
            cooking_time=recipe_data['cooking_time'],
            servings=recipe_data['servings'],
            dosha_balance=recipe_data['dosha_balance'],
            meal_type=recipe_data['meal_type']
        )
        db.session.add(recipe)
    
    # Add sample admin user if not exists
    if not User.query.filter_by(email='admin@ayurveda.com').first():
        admin_password = hashlib.sha256('admin123'.encode()).hexdigest()
        admin_user = User(
            email='admin@ayurveda.com',
            password_hash=admin_password,
            user_type='doctor',
            name='Dr. Admin',
            phone='1234567890'
        )
        db.session.add(admin_user)
    
    db.session.commit()
    print("Database initialized with sample data!")
    print("Sample admin login: admin@ayurveda.com / admin123")

if __name__ == '__main__':
    with app.app_context():
        init_db()
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
