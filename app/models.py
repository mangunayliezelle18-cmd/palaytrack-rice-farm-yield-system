from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from .extensions import db, login_manager

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    display_name = db.Column(db.String(120), nullable=True)

    # Account permissions and status
    role = db.Column(db.String(30), nullable=False, default="viewer")
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    # Optional link for Farm Owner accounts
    farmer_id = db.Column(db.Integer, db.ForeignKey("farmer.id"), nullable=True)
    farmer_profile = db.relationship("Farmer", foreign_keys=[farmer_id])

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def effective_name(self):
        return (self.display_name or "").strip() or self.username

    @property
    def is_administrator(self):
        return self.role == "administrator"

@login_manager.user_loader
def load_user(user_id):
    user = db.session.get(
        User,
        int(user_id),
        populate_existing=True
    )
    return user if user and user.is_active else None
class Farmer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(40))
    address = db.Column(db.String(250))
    farms = db.relationship("Farm", backref="farmer", cascade="all, delete-orphan")

class Farm(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    location = db.Column(db.String(250))
    area_hectares = db.Column(db.Float, nullable=False, default=0)
    farmer_id = db.Column(db.Integer, db.ForeignKey("farmer.id"), nullable=False)
    records = db.relationship("FarmRecord", backref="farm", cascade="all, delete-orphan")

class Season(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    year = db.Column(db.Integer, nullable=False)
    season_type = db.Column(db.String(40), default="Wet Season")
    records = db.relationship("FarmRecord", backref="season", cascade="all, delete-orphan")

class FarmRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farm.id"), nullable=False)
    season_id = db.Column(db.Integer, db.ForeignKey("season.id"), nullable=False)
    rice_variety = db.Column(db.String(100), nullable=False)
    planting_date = db.Column(db.Date)
    harvest_date = db.Column(db.Date)
    harvested_kg = db.Column(db.Float, nullable=False, default=0)
    notes = db.Column(db.Text)
    costs = db.relationship("InputCost", backref="record", cascade="all, delete-orphan")
    @property
    def area(self): return self.farm.area_hectares or 0
    @property
    def yield_per_hectare(self): return self.harvested_kg / self.area if self.area else 0
    @property
    def total_cost(self): return sum(x.amount for x in self.costs)
    @property
    def cost_per_hectare(self): return self.total_cost / self.area if self.area else 0

class InputCost(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    record_id = db.Column(db.Integer, db.ForeignKey("farm_record.id"), nullable=False)
    category = db.Column(db.String(60), nullable=False)
    description = db.Column(db.String(180))
    amount = db.Column(db.Float, nullable=False, default=0)

class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    # Optional personal recipient or role-based recipient
    target_user_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=True, index=True
    )
    target_role = db.Column(db.String(30), nullable=True, index=True)

    # Optional farm scope for farm-related notifications
    farm_id = db.Column(
        db.Integer, db.ForeignKey("farm.id"), nullable=True, index=True
    )

    title = db.Column(db.String(150), nullable=False)
    message = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(40), nullable=False, default="general")

    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(
        db.DateTime, nullable=False,
        server_default=db.func.current_timestamp()
    )



class UserPreference(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True
    )
    theme = db.Column(db.String(20), nullable=False, default="light")
    compact_sidebar = db.Column(db.Boolean, nullable=False, default=False)
    notifications_enabled = db.Column(db.Boolean, nullable=False, default=True)


class SystemSetting(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(80), nullable=False, unique=True, index=True)
    value = db.Column(db.Text, nullable=True)
