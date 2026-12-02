"""
VOICE v4.0 — Flask backend for Render
Supports: SQLite (local dev) + PostgreSQL (Render)
"""
import os
import re
import secrets
from datetime import datetime, timedelta
from functools import wraps

from flask import Flask, request, jsonify, session, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import (
    create_engine, Column, Integer, String, Text, Float, DateTime,
    ForeignKey, UniqueConstraint, func
)
from sqlalchemy.orm import declarative_base, sessionmaker, scoped_session

# ============================================================
# CONFIG
# ============================================================
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

DATABASE_URL = os.environ.get(
    'DATABASE_URL',
    'sqlite:///' + os.path.join(BASE_DIR, 'voice.db')
)
# Render gives postgres:// — SQLAlchemy needs postgresql://
if DATABASE_URL.startswith('postgres://'):
    DATABASE_URL = DATABASE_URL.replace('postgres://', 'postgresql://', 1)

IS_PROD = os.environ.get('RENDER') == 'true'

engine = create_engine(DATABASE_URL, pool_pre_ping=True, echo=False)
SessionLocal = scoped_session(sessionmaker(bind=engine))
Base = declarative_base()

app = Flask(__name__, static_folder=BASE_DIR, static_url_path='')
app.secret_key = os.environ.get('SECRET_KEY', secrets.token_hex(32))
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=IS_PROD,
    PERMANENT_SESSION_LIFETIME=timedelta(days=30),
    JSON_SORT_KEYS=False,
)

# ============================================================
# MODELS
# ============================================================
class User(Base):
    __tablename__ = 'users'
    id         = Column(Integer, primary_key=True)
    name       = Column(String(100), nullable=False)
    username   = Column(String(50), unique=True, nullable=False, index=True)
    email      = Column(String(120), unique=True, nullable=False, index=True)
    pass_hash  = Column(String(255), nullable=False)
    role       = Column(String(20), default='user', nullable=False)
    points     = Column(Integer, default=0)
    balance    = Column(Float, default=0.0)
    streak     = Column(Integer, default=0)
    bio        = Column(Text, default='')
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id, 'name': self.name, 'username': self.username,
            'email': self.email, 'role': self.role, 'points': self.points,
            'balance': self.balance, 'streak': self.streak, 'bio': self.bio,
        }

    def to_public(self):
        return {
            'id': self.id, 'name': self.name, 'username': self.username,
            'role': self.role, 'points': self.points, 'bio': self.bio,
        }


class Post(Base):
    __tablename__ = 'posts'
    id         = Column(Integer, primary_key=True)
    user_id    = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    text       = Column(Text, nullable=False)
    img        = Column(Text, default='')
    tags       = Column(String(255), default='')
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    def to_dict(self, likes=0, comments=None, liked=False):
        u = SessionLocal().query(User).get(self.user_id)
        return {
            'id': self.id, 'user': u.username if u else 'unknown',
            'text': self.text, 'img': self.img, 'tags': self.tags,
            'likes': likes, 'comments': comments or [],
            'liked': liked,
            'time': self.created_at.strftime('%H:%M') if self.created_at else '',
        }


class PostLike(Base):
    __tablename__ = 'post_likes'
    id      = Column(Integer, primary_key=True)
    post_id = Column(Integer, ForeignKey('posts.id'), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    __table_args__ = (UniqueConstraint('post_id', 'user_id', name='uq_post_like'),)


class Comment(Base):
    __tablename__ = 'comments'
    id         = Column(Integer, primary_key=True)
    post_id    = Column(Integer, ForeignKey('posts.id'), nullable=False, index=True)
    user_id    = Column(Integer, ForeignKey('users.id'), nullable=False)
    text       = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        u = SessionLocal().query(User).get(self.user_id)
        return {'user': u.username if u else 'unknown', 'text': self.text,
                'time': self.created_at.strftime('%H:%M') if self.created_at else ''}


class Video(Base):
    __tablename__ = 'videos'
    id         = Column(Integer, primary_key=True)
    user_id    = Column(Integer, ForeignKey('users.id'), nullable=False)
    title      = Column(String(200), nullable=False)
    url        = Column(Text, nullable=False)
    desc_      = Column('desc', Text, default='')
    cat        = Column(String(50), default='')
    views      = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        u = SessionLocal().query(User).get(self.user_id)
        likes = SessionLocal().query(VideoLike).filter_by(video_id=self.id).count()
        return {'id': self.id, 'title': self.title, 'url': self.url,
                'desc': self.desc_, 'cat': self.cat, 'views': self.views,
                'likes': likes, 'user': u.username if u else 'unknown',
                'time': self.created_at.strftime('%H:%M') if self.created_at else ''}


class VideoLike(Base):
    __tablename__ = 'video_likes'
    id       = Column(Integer, primary_key=True)
    video_id = Column(Integer, ForeignKey('videos.id'), nullable=False, index=True)
    user_id  = Column(Integer, ForeignKey('users.id'), nullable=False)
    __table_args__ = (UniqueConstraint('video_id', 'user_id', name='uq_video_like'),)


class Product(Base):
    __tablename__ = 'products'
    id         = Column(Integer, primary_key=True)
    user_id    = Column(Integer, ForeignKey('users.id'), nullable=False)
    name       = Column(String(200), nullable=False)
    price      = Column(Float, nullable=False)
    desc_      = Column('desc', Text, default='')
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {'id': self.id, 'name': self.name, 'price': self.price,
                'desc': self.desc_}


class Ad(Base):
    __tablename__ = 'ads'
    id         = Column(Integer, primary_key=True)
    user_id    = Column(Integer, ForeignKey('users.id'), nullable=False)
    title      = Column(String(200), nullable=False)
    text       = Column(Text, default='')
    region     = Column(String(50), default='🌍 Global')
    budget     = Column(Float, default=100.0)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {'id': self.id, 'title': self.title, 'text': self.text,
                'region': self.region, 'budget': self.budget,
                'time': self.created_at.strftime('%H:%M') if self.created_at else ''}


class Sub(Base):
    __tablename__ = 'subs'
    id         = Column(Integer, primary_key=True)
    user_id    = Column(Integer, ForeignKey('users.id'), nullable=True)
    name       = Column(String(100), nullable=False)
    phone      = Column(String(50), default='')
    plan       = Column(String(50), nullable=False)
    pay        = Column(String(50), default='')
    card       = Column(String(20), default='')
    amount     = Column(Float, default=0.0)
    status     = Column(String(20), default='Pending')
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {'id': self.id, 'name': self.name, 'phone': self.phone,
                'plan': self.plan, 'pay': self.pay, 'card': self.card,
                'amount': self.amount, 'status': self.status,
                'time': self.created_at.strftime('%H:%M') if self.created_at else ''}


class Message(Base):
    __tablename__ = 'messages'
    id         = Column(Integer, primary_key=True)
    from_id    = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    to_id      = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    text       = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        s = SessionLocal()
        f = s.query(User).get(self.from_id)
        t = s.query(User).get(self.to_id)
        return {'from': f.username if f else '?',
                'to': t.username if t else '?',
                'text': self.text,
                'time': self.created_at.strftime('%H:%M') if self.created_at else ''}


class LeaderboardEntry(Base):
    __tablename__ = 'leaderboard'
    id         = Column(Integer, primary_key=True)
    user_id    = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    ms         = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        u = SessionLocal().query(User).get(self.user_id)
        return {'user': u.username if u else '?', 'ms': self.ms}


class Story(Base):
    __tablename__ = 'stories'
    id         = Column(Integer, primary_key=True)
    user_id    = Column(Integer, ForeignKey('users.id'), nullable=False)
    text       = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        u = SessionLocal().query(User).get(self.user_id)
        return {'user': u.username if u else '?', 'text': self.text,
                'time': self.created_at.strftime('%H:%M') if self.created_at else ''}


class Poll(Base):
    __tablename__ = 'polls'
    id         = Column(Integer, primary_key=True)
    user_id    = Column(Integer, ForeignKey('users.id'), nullable=False)
    q          = Column(Text, nullable=False)
    a          = Column(String(200), nullable=False)
    b          = Column(String(200), nullable=False)
    va         = Column(Integer, default=0)
    vb         = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {'id': self.id, 'q': self.q, 'a': self.a, 'b': self.b,
                'va': self.va, 'vb': self.vb}


class PollVote(Base):
    __tablename__ = 'poll_votes'
    id      = Column(Integer, primary_key=True)
    poll_id = Column(Integer, ForeignKey('polls.id'), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    side    = Column(String(1), nullable=False)
    __table_args__ = (UniqueConstraint('poll_id', 'user_id', name='uq_poll_vote'),)


class Group(Base):
    __tablename__ = 'groups'
    id         = Column(Integer, primary_key=True)
    owner_id   = Column(Integer, ForeignKey('users.id'), nullable=False)
    name       = Column(String(100), nullable=False)
    desc_      = Column('desc', Text, default='')
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {'id': self.id, 'name': self.name, 'desc': self.desc_, 'members': 1}


class Event(Base):
    __tablename__ = 'events'
    id         = Column(Integer, primary_key=True)
    user_id    = Column(Integer, ForeignKey('users.id'), nullable=False)
    name       = Column(String(200), nullable=False)
    date       = Column(String(20), default='')
    place      = Column(String(200), default='')
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        count = SessionLocal().query(EventJoin).filter_by(event_id=self.id).count()
        return {'id': self.id, 'name': self.name, 'date': self.date,
                'place': self.place, 'count': count}


class EventJoin(Base):
    __tablename__ = 'event_joins'
    id       = Column(Integer, primary_key=True)
    event_id = Column(Integer, ForeignKey('events.id'), nullable=False, index=True)
    user_id  = Column(Integer, ForeignKey('users.id'), nullable=False)
    __table_args__ = (UniqueConstraint('event_id', 'user_id', name='uq_event_join'),)


class Job(Base):
    __tablename__ = 'jobs'
    id         = Column(Integer, primary_key=True)
    user_id    = Column(Integer, ForeignKey('users.id'), nullable=False)
    title      = Column(String(200), nullable=False)
    salary     = Column(String(50), default='-')
    company    = Column(String(100), default='')
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {'id': self.id, 'title': self.title, 'salary': self.salary,
                'company': self.company}


class Room(Base):
    __tablename__ = 'rooms'
    id         = Column(Integer, primary_key=True)
    owner_id   = Column(Integer, ForeignKey('users.id'), nullable=False)
    name       = Column(String(100), nullable=False)
    topic      = Column(String(200), default='')
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        listeners = SessionLocal().query(RoomJoin).filter_by(room_id=self.id).count()
        return {'id': self.id, 'name': self.name, 'topic': self.topic,
                'listeners': listeners}


class RoomJoin(Base):
    __tablename__ = 'room_joins'
    id      = Column(Integer, primary_key=True)
    room_id = Column(Integer, ForeignKey('rooms.id'), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    __table_args__ = (UniqueConstraint('room_id', 'user_id', name='uq_room_join'),)


class LiveChat(Base):
    __tablename__ = 'live_chat'
    id         = Column(Integer, primary_key=True)
    user_id    = Column(Integer, ForeignKey('users.id'), nullable=False)
    text       = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        u = SessionLocal().query(User).get(self.user_id)
        return {'user': u.username if u else '?', 'text': self.text,
                'time': self.created_at.strftime('%H:%M') if self.created_at else ''}


class Music(Base):
    __tablename__ = 'music'
    id      = Column(Integer, primary_key=True)
    name    = Column(String(200), nullable=False)
    artist  = Column(String(200), default='')
    plays   = Column(Integer, default=0)

    def to_dict(self):
        return {'id': self.id, 'name': self.name, 'artist': self.artist,
                'plays': self.plays}


class Notification(Base):
    __tablename__ = 'notifications'
    id         = Column(Integer, primary_key=True)
    user_id    = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    text       = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {'text': self.text,
                'time': self.created_at.strftime('%H:%M') if self.created_at else ''}


class LogEntry(Base):
    __tablename__ = 'log'
    id         = Column(Integer, primary_key=True)
    text       = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {'text': self.text,
                'time': self.created_at.strftime('%H:%M') if self.created_at else ''}


class AIChat(Base):
    __tablename__ = 'ai_chat'
    id         = Column(Integer, primary_key=True)
    user_id    = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    me         = Column(Integer, default=0)  # 1 = user, 0 = AI
    text       = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {'me': self.me, 'text': self.text}


# ============================================================
# HELPERS
# ============================================================
def get_db():
    return SessionLocal()

def log_event(text):
    s = get_db()
    s.add(LogEntry(text=text))
    s.commit()

def push_notification(user_id, text):
    s = get_db()
    s.add(Notification(user_id=user_id, text=text))
    s.commit()

def current_user():
    uid = session.get('user_id')
    if not uid:
        return None
    return get_db().query(User).get(uid)

def require_auth(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        u = current_user()
        if not u:
            return jsonify({'error': 'Authentication required'}), 401
        return f(u, *args, **kwargs)
    return wrapper

def require_ceo(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        u = current_user()
        if not u or u.role != 'ceo':
            return jsonify({'error': 'CEO access only'}), 403
        return f(u, *args, **kwargs)
    return wrapper

# ============================================================
# DB SNAPSHOT — full state for frontend
# ============================================================
def build_snapshot(user):
    s = get_db()
    users_all = s.query(User).all()
    posts_all = s.query(Post).order_by(Post.created_at.desc()).all()

    posts = []
    for p in posts_all:
        likes = s.query(PostLike).filter_by(post_id=p.id).count()
        cmts = s.query(Comment).filter_by(post_id=p.id).order_by(Comment.created_at).all()
        liked = False
        if user:
            liked = s.query(PostLike).filter_by(post_id=p.id, user_id=user.id).first() is not None
        posts.append(p.to_dict(likes=likes, comments=[c.to_dict() for c in cmts], liked=liked))

    videos = [v.to_dict() for v in s.query(Video).order_by(Video.created_at.desc()).all()]
    products = [p.to_dict() for p in s.query(Product).order_by(Product.created_at.desc()).all()]
    ads = [a.to_dict() for a in s.query(Ad).order_by(Ad.created_at.desc()).all()]
    subs = [x.to_dict() for x in s.query(Sub).order_by(Sub.created_at.desc()).all()]
    stories = [x.to_dict() for x in s.query(Story).order_by(Story.created_at.desc()).all()]
    polls = [p.to_dict() for p in s.query(Poll).order_by(Poll.created_at.desc()).all()]
    groups = [g.to_dict() for g in s.query(Group).order_by(Group.created_at.desc()).all()]
    events = [e.to_dict() for e in s.query(Event).order_by(Event.created_at.desc()).all()]
    jobs = [j.to_dict() for j in s.query(Job).order_by(Job.created_at.desc()).all()]
    rooms = [r.to_dict() for r in s.query(Room).order_by(Room.created_at.desc()).all()]
    live = [l.to_dict() for l in s.query(LiveChat).order_by(LiveChat.created_at.desc()).limit(50).all()][::-1]
    music = [m.to_dict() for m in s.query(Music).all()]
    leaderboard = sorted([l.to_dict() for l in s.query(LeaderboardEntry).all()],
                         key=lambda x: x['ms'])[:10]

    messages = []
    if user:
        msgs = s.query(Message).filter(
            (Message.from_id == user.id) | (Message.to_id == user.id)
        ).order_by(Message.created_at.desc()).limit(50).all()
        messages = [m.to_dict() for m in msgs]

    notifications = []
    if user:
        ns = s.query(Notification).filter_by(user_id=user.id)\
            .order_by(Notification.created_at.desc()).limit(40).all()
        notifications = [n.to_dict() for n in ns]

    ai_chat = []
    if user:
        ai_chat = [c.to_dict() for c in s.query(AIChat).filter_by(user_id=user.id)\
                   .order_by(AIChat.created_at).all()]

    log = [l.to_dict() for l in s.query(LogEntry).order_by(LogEntry.created_at.desc()).limit(50).all()]

    return {
        'version': 4,
        'users': [u.to_public() for u in users_all],
        'posts': posts,
        'videos': videos,
        'products': products,
        'ads': ads,
        'subs': subs,
        'stories': stories,
        'polls': polls,
        'groups': groups,
        'events': events,
        'jobs': jobs,
        'rooms': rooms,
        'live': live,
        'music': music,
        'leaderboard': leaderboard,
        'messages': messages,
        'notifications': notifications,
        'chat': ai_chat,
        'log': log,
        'cart': [],
    }

# ============================================================
# STATIC FILES
# ============================================================
@app.route('/')
def root():
    return send_from_directory(BASE_DIR, 'index.html')

@app.route('/health')
@app.route('/api/health')
def health():
    try:
        get_db().execute(func.now()) if IS_PROD else None
        return jsonify({'status': 'ok', 'db': DATABASE_URL.split(':')[0]})
    except Exception as e:
        return jsonify({'status': 'error', 'detail': str(e)}), 500

# ============================================================
# AUTH
# ============================================================
USERNAME_RE = re.compile(r'^[a-zA-Z0-9_.-]{3,30}$')
EMAIL_RE = re.compile(r'^[^\s@]+@[^\s@]+\.[^\s@]+$')

@app.route('/api/auth/register', methods=['POST'])
def auth_register():
    d = request.get_json() or {}
    name = (d.get('name') or '').strip()
    username = (d.get('username') or '').strip()
    email = (d.get('email') or '').strip().lower()
    password = d.get('password') or ''

    if not name or not username or not email or not password:
        return jsonify({'error': 'All fields required'}), 400
    if not USERNAME_RE.match(username):
        return jsonify({'error': 'Username: a-z, A-Z, 0-9, _ . - (3-30 chars)'}), 400
    if not EMAIL_RE.match(email):
        return jsonify({'error': 'Invalid email format'}), 400
    if len(password) < 6:
        return jsonify({'error': 'Password must be 6+ characters'}), 400

    s = get_db()
    if s.query(User).filter(func.lower(User.username) == username.lower()).first():
        return jsonify({'error': 'Username already taken'}), 400
    if s.query(User).filter(func.lower(User.email) == email.lower()).first():
        return jsonify({'error': 'Email already registered'}), 400

    is_first = s.query(User).count() == 0
    user = User(
        name=name, username=username, email=email,
        pass_hash=generate_password_hash(password),
        role='ceo' if is_first else 'user'
    )
    s.add(user)
    s.commit()
    log_event(('👑 Founder: ' if is_first else 'Register: ') + username)

    session.permanent = True
    session['user_id'] = user.id
    return jsonify({'user': user.to_dict(), 'db': build_snapshot(user)})


@app.route('/api/auth/login', methods=['POST'])
def auth_login():
    d = request.get_json() or {}
    login = (d.get('login') or '').strip().lower()
    password = d.get('password') or ''

    if not login or not password:
        return jsonify({'error': 'Credentials required'}), 400

    s = get_db()
    user = s.query(User).filter(
        (func.lower(User.username) == login) | (func.lower(User.email) == login)
    ).first()

    if not user or not check_password_hash(user.pass_hash, password):
        return jsonify({'error': 'Wrong credentials'}), 401

    session.permanent = True
    session['user_id'] = user.id
    log_event('Login: ' + user.username)
    return jsonify({'user': user.to_dict(), 'db': build_snapshot(user)})


@app.route('/api/auth/logout', methods=['POST'])
def auth_logout():
    u = current_user()
    if u:
        log_event('Logout: ' + u.username)
    session.clear()
    return jsonify({'ok': True})


@app.route('/api/auth/me', methods=['GET'])
def auth_me():
    u = current_user()
    if not u:
        return jsonify({'error': 'Not authenticated'}), 401
    return jsonify({'user': u.to_dict(), 'db': build_snapshot(u)})


@app.route('/api/bootstrap', methods=['GET'])
def bootstrap():
    u = current_user()
    return jsonify({
        'db': build_snapshot(u),
        'user': u.to_dict() if u else None,
        'has_users': get_db().query(User).count() > 0,
    })

# ============================================================
# POSTS
# ============================================================
@app.route('/api/posts', methods=['POST'])
@require_auth
def create_post(u):
    d = request.get_json() or {}
    text = (d.get('text') or '').strip()
    if not text:
        return jsonify({'error': 'Text required'}), 400
    s = get_db()
    p = Post(user_id=u.id, text=text,
             img=d.get('img', ''), tags=d.get('tags', ''))
    s.add(p)
    s.commit()
    log_event('Post: ' + u.username)
    return jsonify({'db': build_snapshot(u)})


@app.route('/api/posts/<int:pid>', methods=['DELETE'])
@require_auth
def delete_post(u, pid):
    s = get_db()
    p = s.query(Post).get(pid)
    if not p:
        return jsonify({'error': 'Not found'}), 404
    if p.user_id != u.id and u.role != 'ceo':
        return jsonify({'error': 'No access'}), 403
    s.delete(p)
    s.commit()
    return jsonify({'db': build_snapshot(u)})


@app.route('/api/posts/<int:pid>/like', methods=['POST'])
@require_auth
def like_post(u, pid):
    s = get_db()
    existing = s.query(PostLike).filter_by(post_id=pid, user_id=u.id).first()
    if existing:
        s.delete(existing)
    else:
        s.add(PostLike(post_id=pid, user_id=u.id))
    s.commit()
    return jsonify({'db': build_snapshot(u)})


@app.route('/api/posts/<int:pid>/comment', methods=['POST'])
@require_auth
def comment_post(u, pid):
    d = request.get_json() or {}
    text = (d.get('text') or '').strip()
    if not text:
        return jsonify({'error': 'Text required'}), 400
    s = get_db()
    s.add(Comment(post_id=pid, user_id=u.id, text=text))
    s.commit()
    return jsonify({'db': build_snapshot(u)})

# ============================================================
# VIDEOS
# ============================================================
@app.route('/api/videos', methods=['POST'])
@require_auth
def create_video(u):
    d = request.get_json() or {}
    if not (d.get('title') and d.get('url')):
        return jsonify({'error': 'Title and URL required'}), 400
    s = get_db()
    s.add(Video(user_id=u.id, title=d['title'], url=d['url'],
                desc_=d.get('desc', ''), cat=d.get('cat', '')))
    s.commit()
    return jsonify({'db': build_snapshot(u)})

@app.route('/api/videos/<int:vid>', methods=['DELETE'])
@require_auth
def delete_video(u, vid):
    s = get_db()
    v = s.query(Video).get(vid)
    if not v:
        return jsonify({'error': 'Not found'}), 404
    if v.user_id != u.id and u.role != 'ceo':
        return jsonify({'error': 'No access'}), 403
    s.delete(v)
    s.commit()
    return jsonify({'db': build_snapshot(u)})

@app.route('/api/videos/<int:vid>/like', methods=['POST'])
@require_auth
def like_video(u, vid):
    s = get_db()
    if s.query(VideoLike).filter_by(video_id=vid, user_id=u.id).first():
        s.query(VideoLike).filter_by(video_id=vid, user_id=u.id).delete()
    else:
        s.add(VideoLike(video_id=vid, user_id=u.id))
    s.commit()
    return jsonify({'db': build_snapshot(u)})

@app.route('/api/videos/<int:vid>/view', methods=['POST'])
@require_auth
def view_video(u, vid):
    s = get_db()
    v = s.query(Video).get(vid)
    if v:
        v.views = (v.views or 0) + 1
        s.commit()
    return jsonify({'db': build_snapshot(u)})

# ============================================================
# PRODUCTS
# ============================================================
@app.route('/api/products', methods=['POST'])
@require_auth
def create_product(u):
    d = request.get_json() or {}
    if not (d.get('name') and d.get('price')):
        return jsonify({'error': 'Name and price required'}), 400
    s = get_db()
    s.add(Product(user_id=u.id, name=d['name'],
                  price=float(d['price']), desc_=d.get('desc', '')))
    s.commit()
    return jsonify({'db': build_snapshot(u)})

# ============================================================
# ADS
# ============================================================
@app.route('/api/ads', methods=['POST'])
@require_auth
def create_ad(u):
    d = request.get_json() or {}
    if not d.get('title'):
        return jsonify({'error': 'Title required'}), 400
    s = get_db()
    s.add(Ad(user_id=u.id, title=d['title'],
             text=d.get('text', ''), region=d.get('region', '🌍 Global'),
             budget=float(d.get('budget', 100))))
    s.commit()
    return jsonify({'db': build_snapshot(u)})

# ============================================================
# SUBS / PAYOUTS
# ============================================================
@app.route('/api/subs', methods=['POST'])
@require_auth
def create_sub(u):
    d = request.get_json() or {}
    name = (d.get('name') or '').strip()
    if not name:
        return jsonify({'error': 'Name required'}), 400
    s = get_db()
    card = re.sub(r'\D', '', d.get('card', ''))[-4:] or '0000'
    s.add(Sub(user_id=u.id, name=name, phone=d.get('phone', ''),
              plan=d.get('plan', 'Premium $4.99'),
              pay=d.get('pay', 'Visa'), card='**** ' + card))
    s.commit()
    log_event('Sub request: ' + name)
    return jsonify({'db': build_snapshot(u)})


@app.route('/api/payouts', methods=['POST'])
@require_auth
def create_payout(u):
    d = request.get_json() or {}
    amount = float(d.get('amount') or 0)
    if amount <= 0:
        return jsonify({'error': 'Amount must be positive'}), 400
    if amount > (u.balance or 0):
        return jsonify({'error': 'Insufficient balance'}), 400
    s = get_db()
    s.add(Sub(user_id=u.id, name=u.username, plan='Creator payout',
              amount=amount, status='Pending'))
    s.commit()
    log_event(f'Payout: {u.username} ${amount}')
    return jsonify({'db': build_snapshot(u)})


@app.route('/api/subs/<int:sid>/approve', methods=['POST'])
@require_ceo
def approve_sub(u, sid):
    s = get_db()
    sub = s.query(Sub).get(sid)
    if not sub:
        return jsonify({'error': 'Not found'}), 404
    sub.status = 'Approved'
    if sub.plan == 'Creator payout' and sub.user_id:
        owner = s.query(User).get(sub.user_id)
        if owner:
            owner.balance = max(0, (owner.balance or 0) - sub.amount)
    s.commit()
    log_event(f'✅ Approved: {sub.name}')
    return jsonify({'db': build_snapshot(u)})


@app.route('/api/subs/<int:sid>/reject', methods=['POST'])
@require_ceo
def reject_sub(u, sid):
    s = get_db()
    sub = s.query(Sub).get(sid)
    if not sub:
        return jsonify({'error': 'Not found'}), 404
    sub.status = 'Rejected'
    s.commit()
    log_event(f'❌ Rejected: {sub.name}')
    return jsonify({'db': build_snapshot(u)})

# ============================================================
# MESSAGES
# ============================================================
@app.route('/api/messages', methods=['POST'])
@require_auth
def send_message(u):
    d = request.get_json() or {}
    to_username = (d.get('to') or '').strip().replace('@', '')
    text = (d.get('text') or '').strip()
    if not to_username or not text:
        return jsonify({'error': 'Recipient and text required'}), 400
    s = get_db()
    recipient = s.query(User).filter(func.lower(User.username) == to_username.lower()).first()
    if not recipient:
        return jsonify({'error': 'User not found'}), 404
    s.add(Message(from_id=u.id, to_id=recipient.id, text=text))
    s.commit()
    return jsonify({'db': build_snapshot(u)})

# ============================================================
# LEADERBOARD
# ============================================================
@app.route('/api/leaderboard', methods=['POST'])
@require_auth
def add_score(u):
    d = request.get_json() or {}
    ms = int(d.get('ms') or 0)
    if ms <= 0:
        return jsonify({'error': 'Invalid score'}), 400
    s = get_db()
    s.add(LeaderboardEntry(user_id=u.id, ms=ms))
    s.commit()
    return jsonify({'db': build_snapshot(u)})

# ============================================================
# STORIES
# ============================================================
@app.route('/api/stories', methods=['POST'])
@require_auth
def create_story(u):
    d = request.get_json() or {}
    text = (d.get('text') or '').strip()
    if not text:
        return jsonify({'error': 'Text required'}), 400
    s = get_db()
    s.add(Story(user_id=u.id, text=text))
    s.commit()
    return jsonify({'db': build_snapshot(u)})

# ============================================================
# POLLS
# ============================================================
@app.route('/api/polls', methods=['POST'])
@require_auth
def create_poll(u):
    d = request.get_json() or {}
    if not (d.get('q') and d.get('a') and d.get('b')):
        return jsonify({'error': 'All fields required'}), 400
    s = get_db()
    s.add(Poll(user_id=u.id, q=d['q'], a=d['a'], b=d['b']))
    s.commit()
    return jsonify({'db': build_snapshot(u)})


@app.route('/api/polls/<int:pid>/vote', methods=['POST'])
@require_auth
def vote_poll(u, pid):
    d = request.get_json() or {}
    side = d.get('side')
    if side not in ('a', 'b'):
        return jsonify({'error': 'side must be a or b'}), 400
    s = get_db()
    if s.query(PollVote).filter_by(poll_id=pid, user_id=u.id).first():
        return jsonify({'error': 'Already voted'}), 400
    p = s.query(Poll).get(pid)
    if not p:
        return jsonify({'error': 'Not found'}), 404
    s.add(PollVote(poll_id=pid, user_id=u.id, side=side))
    if side == 'a':
        p.va = (p.va or 0) + 1
    else:
        p.vb = (p.vb or 0) + 1
    s.commit()
    return jsonify({'db': build_snapshot(u)})

# ============================================================
# GROUPS
# ============================================================
@app.route('/api/groups', methods=['POST'])
@require_auth
def create_group(u):
    d = request.get_json() or {}
    if not d.get('name'):
        return jsonify({'error': 'Name required'}), 400
    s = get_db()
    s.add(Group(owner_id=u.id, name=d['name'], desc_=d.get('desc', '')))
    s.commit()
    return jsonify({'db': build_snapshot(u)})

# ============================================================
# EVENTS
# ============================================================
@app.route('/api/events', methods=['POST'])
@require_auth
def create_event(u):
    d = request.get_json() or {}
    if not (d.get('name') and d.get('date')):
        return jsonify({'error': 'Name and date required'}), 400
    s = get_db()
    s.add(Event(user_id=u.id, name=d['name'], date=d['date'], place=d.get('place', '')))
    s.commit()
    return jsonify({'db': build_snapshot(u)})


@app.route('/api/events/<int:eid>/join', methods=['POST'])
@require_auth
def join_event(u, eid):
    s = get_db()
    if s.query(EventJoin).filter_by(event_id=eid, user_id=u.id).first():
        return jsonify({'error': 'Already joined'}), 400
    s.add(EventJoin(event_id=eid, user_id=u.id))
    s.commit()
    return jsonify({'db': build_snapshot(u)})

# ============================================================
# JOBS
# ============================================================
@app.route('/api/jobs', methods=['POST'])
@require_auth
def create_job(u):
    d = request.get_json() or {}
    if not d.get('title'):
        return jsonify({'error': 'Title required'}), 400
    s = get_db()
    s.add(Job(user_id=u.id, title=d['title'],
              salary=d.get('salary', '-'), company=d.get('company', u.username)))
    s.commit()
    return jsonify({'db': build_snapshot(u)})

# ============================================================
# ROOMS
# ============================================================
@app.route('/api/rooms', methods=['POST'])
@require_auth
def create_room(u):
    d = request.get_json() or {}
    if not d.get('name'):
        return jsonify({'error': 'Name required'}), 400
    s = get_db()
    s.add(Room(owner_id=u.id, name=d['name'], topic=d.get('topic', '')))
    s.commit()
    return jsonify({'db': build_snapshot(u)})


@app.route('/api/rooms/<int:rid>/join', methods=['POST'])
@require_auth
def join_room(u, rid):
    s = get_db()
    if s.query(RoomJoin).filter_by(room_id=rid, user_id=u.id).first():
        return jsonify({'error': 'Already in room'}), 400
    s.add(RoomJoin(room_id=rid, user_id=u.id))
    s.commit()
    return jsonify({'db': build_snapshot(u)})

# ============================================================
# LIVE CHAT
# ============================================================
@app.route('/api/live', methods=['POST'])
@require_auth
def send_live(u):
    d = request.get_json() or {}
    text = (d.get('text') or '').strip()
    if not text:
        return jsonify({'error': 'Text required'}), 400
    s = get_db()
    s.add(LiveChat(user_id=u.id, text=text))
    s.commit()
    return jsonify({'db': build_snapshot(u)})

# ============================================================
# MUSIC
# ============================================================
@app.route('/api/music', methods=['POST'])
@require_auth
def create_music(u):
    d = request.get_json() or {}
    if not d.get('name'):
        return jsonify({'error': 'Name required'}), 400
    s = get_db()
    s.add(Music(name=d['name'], artist=d.get('artist', u.username)))
    s.commit()
    return jsonify({'db': build_snapshot(u)})


@app.route('/api/music/<int:mid>/play', methods=['POST'])
@require_auth
def play_music(u, mid):
    s = get_db()
    m = s.query(Music).get(mid)
    if m:
        m.plays = (m.plays or 0) + 1
        s.commit()
    return jsonify({'db': build_snapshot(u)})

# ============================================================
# USER PROFILE / CHALLENGE
# ============================================================
@app.route('/api/users/me/bio', methods=['POST'])
@require_auth
def update_bio(u):
    d = request.get_json() or {}
    s = get_db()
    user = s.query(User).get(u.id)
    user.bio = d.get('bio', '')
    s.commit()
    return jsonify({'db': build_snapshot(u)})


@app.route('/api/users/me/challenge', methods=['POST'])
@require_auth
def do_challenge(u):
    s = get_db()
    user = s.query(User).get(u.id)
    user.points = (user.points or 0) + 10
    user.streak = (user.streak or 0) + 1
    s.commit()
    return jsonify({'db': build_snapshot(u)})

# ============================================================
# AI CHAT
# ============================================================
@app.route('/api/chat', methods=['POST'])
@require_auth
def ai_chat(u):
    d = request.get_json() or {}
    q = (d.get('text') or '').strip()
    if not q:
        return jsonify({'error': 'Text required'}), 400
    answer = ai_reply(q)
    s = get_db()
    s.add(AIChat(user_id=u.id, me=1, text=q))
    s.add(AIChat(user_id=u.id, me=0, text=answer))
    s.commit()
    return jsonify({'db': build_snapshot(u)})


@app.route('/api/chat/clear', methods=['POST'])
@require_auth
def clear_ai_chat(u):
    s = get_db()
    s.query(AIChat).filter_by(user_id=u.id).delete()
    s.commit()
    return jsonify({'db': build_snapshot(u)})


def ai_reply(q):
    low = q.lower()
    if any(w in low for w in ['salom', 'hello', 'hi', 'привет']):
        return '👋 Hello! Ask me about subscription, ads, or creator income.'
    if any(w in low for w in ['price', 'narx', 'obuna', 'subscription']):
        return '💎 Premium $4.99, 🚀 Business $19.99, 📣 Ads Pro $49.99 per month.'
    if 'ads' in low or 'reklama' in low:
        return '📣 4x ROI: $1 = 40 views, 2 clicks, $4 return.'
    if 'creator' in low or 'daromad' in low:
        return '💰 $2 per 1000 views. Request payout from Creator.'
    if 'voice' in low:
        return 'VOICE — international social network with Video, Games, AI, Market, Ads.'
    return '🤖 I can help with: subscription, ads, creator, video, games. Ask anything!'


@app.route('/api/notifications', methods=['GET'])
@require_auth
def get_notifications(u):
    s = get_db()
    ns = s.query(Notification).filter_by(user_id=u.id)\
        .order_by(Notification.created_at.desc()).limit(40).all()
    return jsonify({'notifications': [n.to_dict() for n in ns]})

# ============================================================
# CEO / ADMIN
# ============================================================
@app.route('/api/users', methods=['GET'])
@require_ceo
def list_users(u):
    s = get_db()
    return jsonify({'users': [x.to_dict() for x in s.query(User).all()]})


@app.route('/api/users/<int:uid>/promote', methods=['POST'])
@require_ceo
def promote_user(u, uid):
    s = get_db()
    target = s.query(User).get(uid)
    if not target:
        return jsonify({'error': 'Not found'}), 404
    target.role = 'ceo'
    s.commit()
    log_event('👑 Promoted: ' + target.username)
    return jsonify({'db': build_snapshot(u)})


@app.route('/api/users/<int:uid>/demote', methods=['POST'])
@require_ceo
def demote_user(u, uid):
    if uid == u.id:
        return jsonify({'error': 'Cannot demote yourself'}), 400
    s = get_db()
    target = s.query(User).get(uid)
    if not target:
        return jsonify({'error': 'Not found'}), 404
    target.role = 'user'
    s.commit()
    log_event('Demoted: ' + target.username)
    return jsonify({'db': build_snapshot(u)})


@app.route('/api/log', methods=['GET'])
@require_ceo
def get_log(u):
    s = get_db()
    logs = s.query(LogEntry).order_by(LogEntry.created_at.desc()).limit(50).all()
    return jsonify({'log': [l.to_dict() for l in logs]})

# ============================================================
# ERROR HANDLERS
# ============================================================
@app.errorhandler(404)
def not_found(e):
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Not found'}), 404
    return send_from_directory(BASE_DIR, 'index.html')

@app.errorhandler(500)
def server_error(e):
    return jsonify({'error': 'Internal server error'}), 500

# ============================================================
# INIT DB
# ============================================================
def init_db():
    Base.metadata.create_all(engine)
    # Seed 3 default tracks
    s = get_db()
    if s.query(Music).count() == 0:
        for i in range(1, 4):
            s.add(Music(name=f'Voice Hit {i}', artist='VOICE Records'))
        s.commit()

# ============================================================
# MAIN
# ============================================================
if __name__ == '__main__':
    init_db()
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=not IS_PROD)
else:
    # When run by gunicorn on Render
    init_db()
