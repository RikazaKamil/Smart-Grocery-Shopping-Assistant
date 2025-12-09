import tkinter as tk
from tkinter import messagebox
import json
import datetime
from datetime import timedelta
import difflib
import os
from plyer import notification  # Requires: pip install plyer

# ==========================================
# BACKEND LOGIC
# ==========================================
class SmartGroceryBackend:
    def __init__(self, data_file="grocery_data.json"):
        self.data_file = data_file
        
        # 1. Knowledge Base: Healthy Substitutions
        self.healthy_alternatives = {
            "white bread": "brown bread",
            "sugar": "honey",
            "soda": "sparkling water",
            "chips": "air-popped popcorn",
            "milk chocolate": "dark chocolate",
            "white rice": "brown rice",
            "ice cream": "frozen yogurt"
        }

        # 2. Knowledge Base: Consumption Rate (How fast you EAT it)
        # Used for Prediction: "You usually buy this every X days"
        self.consumption_rates = {
            "milk": 7,
            "eggs": 10,
            "bread": 5,
            "butter": 14,
            "apples": 6,
            "banana": 4,
            "chicken": 5,
            "rice": 30
        }

        # 3. Knowledge Base: Shelf Life (How fast it ROTS)
        # Used for Expiry Alerts: "This will go bad in X days"
        self.shelf_life_db = {
            "milk": 7,
            "eggs": 21,
            "bread": 5,
            "chicken": 3,
            "rice": 365,       # Lasts a year
            "canned beans": 730, # Lasts 2 years
            "lettuce": 5,
            "banana": 5,
            "butter": 60
        }
        
        # Combine keys for fuzzy matching universe
        all_keys = (list(self.healthy_alternatives.keys()) + 
                    list(self.consumption_rates.keys()) + 
                    list(self.shelf_life_db.keys()) +
                    list(self.healthy_alternatives.values()))
        self.known_items = list(set(all_keys))

        # State Variables
        self.purchase_history = {}
        self.shopping_list = []
        
        self.load_data()

    def load_data(self):
        """Loads history from JSON and converts string dates back to objects."""
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r') as f:
                    data = json.load(f)
                    
                self.purchase_history = {}
                for item, details in data.get("history", {}).items():
                    self.purchase_history[item] = {
                        'purchase_date': datetime.date.fromisoformat(details['purchase_date']),
                        'expiry_date': datetime.date.fromisoformat(details['expiry_date'])
                    }
                self.shopping_list = data.get("list", [])
            except Exception as e:
                print(f"Error loading data: {e}")
                self.purchase_history = {}
                self.shopping_list = []

    def save_data(self):
        """Converts dates to strings and saves to JSON."""
        history_serializable = {}
        for item, details in self.purchase_history.items():
            history_serializable[item] = {
                'purchase_date': details['purchase_date'].isoformat(),
                'expiry_date': details['expiry_date'].isoformat()
            }
            
        data = {
            "history": history_serializable,
            "list": self.shopping_list
        }
        
        try:
            with open(self.data_file, 'w') as f:
                json.dump(data, f, indent=4)
        except Exception as e:
            print(f"Error saving data: {e}")

    def fuzzy_match(self, user_input):
        """Finds the closest match for typos."""
        user_input = user_input.lower().strip()
        matches = difflib.get_close_matches(user_input, self.known_items, n=1, cutoff=0.6)
        return matches[0] if matches else user_input

    def check_health(self, item):
        """Returns the healthy alternative if one exists."""
        return self.healthy_alternatives.get(item)

    def get_health_recommendations(self, shopping_list):
        """
        Returns health recommendations for items in shopping list.
        Provides detailed substitution advice.
        """
        recommendations = []
        for item in shopping_list:
            item_lower = item.lower()
            if item_lower in self.healthy_alternatives:
                alternative = self.healthy_alternatives[item_lower]
                recommendations.append({
                    'item': item,
                    'alternative': alternative,
                    'message': f"Switch '{item}' → '{alternative}' for better health"
                })
        return recommendations



    def get_repurchase_suggestions(self):
        """
        Rule-based reasoning: Suggests items based on purchase history.
        Returns: List of (item, reason, days_since) tuples
        """
        today = datetime.date.today()
        suggestions = []
        
        for item, data in self.purchase_history.items():
            days_since = (today - data['purchase_date']).days
            
            # Rule 1: Item was bought recently (within last 30 days)
            if 0 < days_since <= 30:
                consumption_rate = self.consumption_rates.get(item.lower(), 7)
                if days_since >= consumption_rate:
                    reason = f"Usually restock every {consumption_rate} days"
                    suggestions.append((item, reason, days_since))
            
            # Rule 2: Popular staples (even if not in consumption_rates)
            # These are inferred from knowledge base
            elif item.lower() in self.shelf_life_db:
                shelf_life = self.shelf_life_db.get(item.lower(), 30)
                if days_since >= shelf_life * 0.7:  # Suggest when ~70% consumed
                    reason = "Typical staple - time for restock"
                    suggestions.append((item, reason, days_since))
        
        return suggestions



    def get_expiry_reminders(self):
        """
        Advanced expiry reminder system.
        Returns detailed expiry information with action recommendations.
        """
        today = datetime.date.today()
        reminders = []
        
        for item, data in self.purchase_history.items():
            days_left = (data['expiry_date'] - today).days
            expiry_date = data['expiry_date']
            
            if days_left < 0:
                # Expired
                reminders.append({
                    'status': 'expired',
                    'item': item,
                    'days_left': days_left,
                    'expiry_date': expiry_date,
                    'message': f"❌ {item.title()} expired {abs(days_left)} days ago on {expiry_date}",
                    'action': 'DISCARD'
                })
            elif days_left == 0:
                # Expires today
                reminders.append({
                    'status': 'expires_today',
                    'item': item,
                    'days_left': 0,
                    'expiry_date': expiry_date,
                    'message': f"⛔ {item.title()} EXPIRES TODAY",
                    'action': 'USE TODAY'
                })
            elif 1 <= days_left <= 2:
                # Expiring very soon (1-2 days)
                reminders.append({
                    'status': 'urgent',
                    'item': item,
                    'days_left': days_left,
                    'expiry_date': expiry_date,
                    'message': f"🔴 {item.title()}: Use within {days_left} day(s)",
                    'action': 'COOK SOON'
                })
            elif 3 <= days_left <= 7:
                # Coming up (3-7 days)
                reminders.append({
                    'status': 'soon',
                    'item': item,
                    'days_left': days_left,
                    'expiry_date': expiry_date,
                    'message': f"🟡 {item.title()}: Expires in {days_left} days",
                    'action': 'PLAN MEAL'
                })
        
        return reminders

    def trigger_desktop_notification(self):
        """Sends a system popup if items are expiring soon."""
        today = datetime.date.today()
        expiring_items = []
        
        for item, data in self.purchase_history.items():
            days_left = (data['expiry_date'] - today).days
            if 0 <= days_left <= 2: # Very urgent (0-2 days)
                expiring_items.append(f"{item} ({days_left}d)")
        
        if expiring_items:
            msg = ", ".join(expiring_items)
            try:
                notification.notify(
                    title='Grocery Alert: Use these soon!',
                    message=f"Expiring: {msg}",
                    app_name='Smart Grocery Assistant',
                    timeout=10
                )
            except Exception as e:
                print(f"Notification failed: {e}")

    def add_to_history_simulated(self, item):
        """
        Adds item to history with a smart expiry date based on Shelf Life DB.
        Stores item in lowercase for consistency.
        """
        today = datetime.date.today()
        item_lower = item.lower()
        
        # Look up shelf life, default to 7 days if unknown
        days_valid = self.shelf_life_db.get(item_lower, 7)
        
        self.purchase_history[item_lower] = {
            'purchase_date': today,
            'expiry_date': today + timedelta(days=days_valid)
        }

# ==========================================
# FRONTEND (GUI)
# ==========================================
class GroceryApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Smart Grocery Assistant")
        self.root.geometry("550x650")
        
        self.backend = SmartGroceryBackend()

        # Handle Exit to Save Data
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        # UI Setup
        self.setup_ui()
        self.refresh_list()
        self.run_predictions()
        
        # Trigger Desktop Notification on Startup
        self.root.after(1000, self.backend.trigger_desktop_notification)

    def setup_ui(self):
        # Header
        header_frame = tk.Frame(self.root, bg="#2E7D32")
        header_frame.pack(fill=tk.X)
        tk.Label(header_frame, text="🛒 Smart Grocery Assistant", font=("Helvetica", 16, "bold"), bg="#2E7D32", fg="white", pady=10).pack()

        # Input Area
        input_frame = tk.Frame(self.root, pady=10)
        input_frame.pack()
        
        tk.Label(input_frame, text="Item Name:").pack(side=tk.LEFT, padx=5)
        self.entry_item = tk.Entry(input_frame, width=25, font=("Arial", 12))
        self.entry_item.pack(side=tk.LEFT, padx=5)
        self.entry_item.bind('<Return>', lambda event: self.add_item())
        
        btn_add = tk.Button(input_frame, text="Add to List", command=self.add_item, bg="#4CAF50", fg="white", font=("Arial", 10, "bold"))
        btn_add.pack(side=tk.LEFT, padx=5)

        # Alerts Section
        tk.Label(self.root, text="🔔 Predictions & Expiry Alerts", font=("Arial", 10, "bold"), fg="#D32F2F").pack(pady=(10, 0))
        self.txt_alerts = tk.Text(self.root, height=8, width=60, bg="#FFF3E0", state=tk.DISABLED, font=("Consolas", 9))
        self.txt_alerts.pack(pady=5)

        # List Section
        tk.Label(self.root, text="📝 Current Shopping List", font=("Arial", 10, "bold")).pack(pady=(10, 0))
        self.listbox = tk.Listbox(self.root, width=60, height=10, font=("Arial", 11))
        self.listbox.pack(pady=5)
        
        # Action Buttons
        btn_frame = tk.Frame(self.root)
        btn_frame.pack(pady=10)
        
        tk.Button(btn_frame, text="Remove Selected", command=self.remove_item, width=15).pack(side=tk.LEFT, padx=5)
        
        # Simulation Button
        tk.Button(self.root, text="✅ Mark as Bought", command=self.simulate_purchase, bg="#2196F3", fg="white", font=("Arial", 10, "bold")).pack(pady=5)
        tk.Label(self.root, text="(Moves items to History & Updates Expiry)", font=("Arial", 8), fg="gray").pack()

    def add_item(self):
        raw_input = self.entry_item.get()
        if not raw_input: return

        # 1. Fuzzy Matching
        item = self.backend.fuzzy_match(raw_input)
        if item != raw_input.lower().strip():
            if not messagebox.askyesno("Typo Detected", f"Did you mean '{item}' instead of '{raw_input}'?"):
                item = raw_input.lower().strip()
        
        item = item.lower()  # Ensure consistency

        # 2. Rule-Based Suggestion: Check if item was bought before
        if item in self.backend.purchase_history:
            last_purchase = self.backend.purchase_history[item]['purchase_date']
            days_ago = (datetime.date.today() - last_purchase).days
            if days_ago > 0:
                if messagebox.askyesno(
                    "Repeat Purchase",
                    f"You bought {item} {days_ago} days ago.\nShould I add it again?"
                ):
                    pass  # Continue to add
                else:
                    self.entry_item.delete(0, tk.END)
                    return

        # 3. Health Check
        alternative = self.backend.check_health(item)
        if alternative:
            if messagebox.askyesno("Health Tip 💡", f"'{item}' is considered unhealthy.\nSwitch to '{alternative}' for a healthier choice?"):
                item = alternative

        # Add to list
        if item not in self.backend.shopping_list:
            self.backend.shopping_list.append(item)
            self.refresh_list()
            self.entry_item.delete(0, tk.END)
            self.run_predictions()  # Refresh alerts
        else:
            messagebox.showinfo("Info", "Item already in list.")

    def remove_item(self):
        try:
            selection = self.listbox.curselection()
            if selection:
                item = self.backend.shopping_list[selection[0]]
                self.backend.shopping_list.remove(item)
                self.refresh_list()
        except IndexError:
            pass

    def refresh_list(self):
        self.listbox.delete(0, tk.END)
        for item in self.backend.shopping_list:
            self.listbox.insert(tk.END, item.capitalize())

    def run_predictions(self):
        """Updates the text box with warnings and suggestions using rule-based reasoning."""
        alerts = []
        
        # === EXPIRY ALERTS (Highest Priority) ===
        expiry_reminders = self.backend.get_expiry_reminders()
        
        # Group by urgency
        expired = [r for r in expiry_reminders if r['status'] == 'expired']
        urgent = [r for r in expiry_reminders if r['status'] in ['expires_today', 'urgent']]
        soon = [r for r in expiry_reminders if r['status'] == 'soon']
        
        if expired:
            alerts.append("❌ EXPIRED ITEMS (Remove):")
            for item in expired:
                alerts.append(f"   {item['message']}")
            alerts.append("")
        
        if urgent:
            alerts.append("⛔ USE IMMEDIATELY:")
            for item in urgent:
                alerts.append(f"   {item['message']} ({item['action']})")
            alerts.append("")
        
        if soon:
            alerts.append("📅 Plan Usage:")
            for item in soon:
                alerts.append(f"   {item['message']}")
            if expired or urgent:
                pass
            else:
                alerts.append("")
        
        # === RULE-BASED REPURCHASE SUGGESTIONS ===
        repurchase_suggestions = self.backend.get_repurchase_suggestions()
        if repurchase_suggestions:
            if alerts:
                alerts.append("-" * 45)
            alerts.append("💡 Smart Repurchase Suggestions:")
            for item, reason, days_since in repurchase_suggestions:
                if item not in self.backend.shopping_list:
                    alerts.append(f"   ↻ {item.title()} ({days_since} days ago)")
                    alerts.append(f"      Reason: {reason}")
        
        # === HEALTH RECOMMENDATIONS (If items in list) ===
        health_recs = []
        for item in self.backend.shopping_list:
            alt = self.backend.check_health(item)
            if alt:
                health_recs.append((item, alt))
        
        if health_recs:
            if alerts:
                alerts.append("-" * 45)
            alerts.append("🥗 Healthier Choices Available:")
            for item, alt in health_recs:
                alerts.append(f"   {item.title()} → {alt.title()}")
        
        # Display in UI
        self.txt_alerts.config(state=tk.NORMAL)
        self.txt_alerts.delete(1.0, tk.END)
        if alerts:
            self.txt_alerts.insert(tk.END, "\n".join(alerts))
        else:
            self.txt_alerts.insert(tk.END, "✅ No urgent alerts. Pantry looks good!")
        self.txt_alerts.config(state=tk.DISABLED)

    def simulate_purchase(self):
        """
        Simulates going to the store. 
        Moves items from 'List' to 'History'.
        Calculates expiry dates based on the Shelf Life DB.
        """
        if not self.backend.shopping_list:
            messagebox.showinfo("Empty", "List is empty! Add items first.")
            return
            
        for item in self.backend.shopping_list:
            self.backend.add_to_history_simulated(item)
        
        self.backend.shopping_list.clear()
        self.refresh_list()
        self.run_predictions()
        messagebox.showinfo("Success", "Items marked as bought!\nCheck the JSON file to see saved dates.")

    def on_closing(self):
        self.backend.save_data()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = GroceryApp(root)
    root.mainloop()