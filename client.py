import json
import socket
import threading
import tkinter as tk
from datetime import datetime
from tkinter import scrolledtext, messagebox, ttk

class ChatClient:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("💬 Chat - Privé & Broadcast")
        self.root.geometry("650x750")
        self.root.configure(bg='#2b2b2b')
        
        self.socket = None
        self.connected = False
        self.pseudo = ""
        self.receive_thread_running = False
        self.setup_ui()
        
    def setup_ui(self):
        # Style
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('TButton', background='#404040', foreground='white', borderwidth=0)
        style.configure('TLabel', background='#2b2b2b', foreground='white')
        style.configure('TFrame', background='#2b2b2b')
        style.configure('TEntry', fieldbackground='#404040', foreground='white')
        
        # Frame connexion
        conn = ttk.Frame(self.root, padding=10)
        conn.pack(fill=tk.X)
        
        ttk.Label(conn, text="🌐 IP:").grid(row=0, column=0, sticky='w')
        self.host = ttk.Entry(conn, width=12)
        self.host.insert(0, "127.0.0.1")
        self.host.grid(row=0, column=1, padx=5, pady=2)
        
        ttk.Label(conn, text="🔌 Port:").grid(row=0, column=2, sticky='w')
        self.port = ttk.Entry(conn, width=6)
        self.port.insert(0, "5000")
        self.port.grid(row=0, column=3, padx=5, pady=2)
        
        ttk.Label(conn, text="👤 Pseudo:").grid(row=0, column=4, sticky='w')
        self.pseudo_entry = ttk.Entry(conn, width=12)
        self.pseudo_entry.grid(row=0, column=5, padx=5, pady=2)
        
        self.connect_btn = ttk.Button(conn, text="🔌 Connexion", command=self.connect)
        self.connect_btn.grid(row=1, column=0, columnspan=3, pady=5, sticky='w')
        
        self.status = ttk.Label(conn, text="⚫ Hors ligne")
        self.status.grid(row=1, column=4, columnspan=2, pady=5, sticky='e')
        
        # Frame pour le type de message
        type_frame = ttk.Frame(self.root, padding=5)
        type_frame.pack(fill=tk.X)
        
        ttk.Label(type_frame, text="📨 Envoyer à:", font=('Arial', 10, 'bold')).pack(side=tk.LEFT, padx=5)
        
        self.target_var = tk.StringVar(value="all")
        ttk.Radiobutton(type_frame, text="📢 Tout le monde", variable=self.target_var, 
                       value="all").pack(side=tk.LEFT, padx=10)
        ttk.Radiobutton(type_frame, text="🔒 Message privé", variable=self.target_var, 
                       value="private").pack(side=tk.LEFT, padx=10)
        
        # Liste des connectés (pour les messages privés)
        list_frame = ttk.Frame(self.root, padding=5)
        list_frame.pack(fill=tk.X)
        
        ttk.Label(list_frame, text="👥 Connectés:", font=('Arial', 10, 'bold')).pack(anchor=tk.W, padx=5)
        
        listbox_frame = ttk.Frame(list_frame)
        listbox_frame.pack(fill=tk.X, padx=5)
        
        self.users_list = tk.Listbox(listbox_frame, height=4, bg='#404040', fg='white',
                                     selectbackground='#5a5a5a', borderwidth=0,
                                     exportselection=False)
        self.users_list.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        self.users_list.bind('<<ListboxSelect>>', self.on_user_select)
        
        # Info sur la sélection
        self.selection_label = ttk.Label(list_frame, text="Aucun destinataire sélectionné", 
                                         foreground='#ffaa00')
        self.selection_label.pack(anchor=tk.W, padx=5, pady=2)
        
        # Zone de chat
        chat_frame = ttk.Frame(self.root)
        chat_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        self.chat = scrolledtext.ScrolledText(chat_frame, state=tk.DISABLED, height=12,
                                             bg='#1e1e1e', fg='white', 
                                             font=('Consolas', 10), borderwidth=0,
                                             wrap=tk.WORD)
        self.chat.pack(fill=tk.BOTH, expand=True)
        
        # Configuration des tags
        self.chat.tag_config("time", foreground="#888888")
        self.chat.tag_config("me_broadcast", foreground="#00cc00", font=('Consolas', 10, 'bold'))
        self.chat.tag_config("me_private", foreground="#00ffff", font=('Consolas', 10, 'bold'))
        self.chat.tag_config("other_broadcast", foreground="#ffaa00", font=('Consolas', 10, 'bold'))
        self.chat.tag_config("other_private", foreground="#ff66ff", font=('Consolas', 10, 'bold'))
        self.chat.tag_config("system", foreground="#ff5555", font=('Consolas', 10, 'bold'))
        
        # Zone de saisie
        send_frame = ttk.Frame(self.root, padding=10)
        send_frame.pack(fill=tk.X)
        
        self.message = ttk.Entry(send_frame, font=('Arial', 11))
        self.message.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5), ipady=5)
        self.message.bind("<Return>", lambda e: self.send_message())
        
        self.send_btn = ttk.Button(send_frame, text="📤 Envoyer", command=self.send_message,
                                  state=tk.DISABLED)
        self.send_btn.pack(side=tk.RIGHT)
        
        # Bouton déconnexion
        self.manual_disconnect_btn = ttk.Button(self.root, text="❌ Déconnexion", 
                                                command=self.disconnect, state=tk.DISABLED)
        self.manual_disconnect_btn.pack(pady=5)
        
    def on_user_select(self, event):
        """Quand un utilisateur est sélectionné dans la liste"""
        selection = self.users_list.curselection()
        if selection:
            user = self.users_list.get(selection[0]).replace("👤 ", "")
            self.selection_label.config(text=f"📨 Envoi privé à: {user}")
            self.target_var.set("private")
        else:
            self.selection_label.config(text="Aucun destinataire sélectionné")
        
    def add_message(self, msg_type, sender, message, time=None, recipient=None):
        if not time:
            time = datetime.now().strftime("%H:%M")
        
        self.chat.config(state=tk.NORMAL)
        
        if msg_type == "broadcast":
            if sender == self.pseudo:
                # Mon message broadcast
                self.chat.insert(tk.END, f"[{time}] ", "time")
                self.chat.insert(tk.END, f"📢 Vous (à tous): ", "me_broadcast")
                self.chat.insert(tk.END, f"{message}\n\n")
            else:
                # Message broadcast d'un autre
                self.chat.insert(tk.END, f"[{time}] ", "time")
                self.chat.insert(tk.END, f"📢 {sender} (à tous): ", "other_broadcast")
                self.chat.insert(tk.END, f"{message}\n\n")
                
        elif msg_type == "private":
            if sender == self.pseudo:
                # Mon message privé à quelqu'un
                self.chat.insert(tk.END, f"[{time}] ", "time")
                self.chat.insert(tk.END, f"🔒 Vous (à {recipient}): ", "me_private")
                self.chat.insert(tk.END, f"{message}\n\n")
            else:
                # Message privé reçu
                self.chat.insert(tk.END, f"[{time}] ", "time")
                self.chat.insert(tk.END, f"🔒 {sender} (privé): ", "other_private")
                self.chat.insert(tk.END, f"{message}\n\n")
                
        elif msg_type == "system":
            self.chat.insert(tk.END, f"   ⚙️ {message}   \n\n", "system")
        
        self.chat.config(state=tk.DISABLED)
        self.chat.see(tk.END)
        
    def connect(self):
        try:
            pseudo = self.pseudo_entry.get().strip()
            if not pseudo:
                messagebox.showerror("Erreur", "Entrez un pseudo")
                return
                
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(3.0)
            self.socket.connect((self.host.get(), int(self.port.get())))
            
            self.socket.send(json.dumps({"pseudo": pseudo}).encode())
            
            response_data = self.socket.recv(1024).decode()
            response = json.loads(response_data)
            
            if response.get("type") == "ok":
                self.connected = True
                self.pseudo = pseudo
                self.receive_thread_running = True
                
                self.status.config(text="🟢 Connecté")
                self.connect_btn.config(state=tk.DISABLED, text="✅ Connecté")
                self.send_btn.config(state=tk.NORMAL)
                self.manual_disconnect_btn.config(state=tk.NORMAL)
                self.pseudo_entry.config(state=tk.DISABLED)
                self.host.config(state=tk.DISABLED)
                self.port.config(state=tk.DISABLED)
                
                self.add_message("system", "", f"Connecté en tant que {pseudo}")
                
                threading.Thread(target=self.receive_messages, daemon=True).start()
            else:
                self.socket.close()
                messagebox.showerror("Erreur", response.get("message", "Connexion refusée"))
                
        except Exception as e:
            messagebox.showerror("Erreur", f"Erreur de connexion: {e}")
            
    def disconnect(self):
        if self.connected:
            self.connected = False
            self.receive_thread_running = False
            
            if self.socket:
                try:
                    self.socket.close()
                except:
                    pass
                self.socket = None
                    
            self.status.config(text="⚫ Hors ligne")
            self.connect_btn.config(state=tk.NORMAL, text="🔌 Connexion")
            self.send_btn.config(state=tk.DISABLED)
            self.manual_disconnect_btn.config(state=tk.DISABLED)
            self.pseudo_entry.config(state=tk.NORMAL)
            self.host.config(state=tk.NORMAL)
            self.port.config(state=tk.NORMAL)
            self.users_list.delete(0, tk.END)
            self.selection_label.config(text="Aucun destinataire sélectionné")
            self.add_message("system", "", "Déconnecté")
        
    def receive_messages(self):
        while self.connected and self.receive_thread_running:
            try:
                self.socket.settimeout(0.5)
                data = self.socket.recv(4096).decode()
                
                if not data:
                    break
                    
                msg = json.loads(data)
                
                if msg.get("type") == "broadcast":
                    self.root.after(0, self.add_message, 
                                   "broadcast",
                                   msg["sender"], 
                                   msg["message"], 
                                   msg.get("time"))
                                   
                elif msg.get("type") == "private":
                    self.root.after(0, self.add_message,
                                   "private",
                                   msg["sender"],
                                   msg["message"],
                                   msg.get("time"))
                                   
                elif msg.get("type") == "private_sent":
                    self.root.after(0, self.add_message,
                                   "private",
                                   self.pseudo,
                                   msg["message"],
                                   msg.get("time"),
                                   msg["recipient"])
                                   
                elif msg.get("type") == "clients":
                    self.root.after(0, self.update_users, msg["users"])
                    
                elif msg.get("type") == "error":
                    self.root.after(0, self.add_message, "system", "", f"Erreur: {msg['message']}")
                    
            except socket.timeout:
                continue
            except Exception as e:
                print(f"Erreur réception: {e}")
                break
                
        if self.connected:
            self.root.after(0, self.disconnect)
            
    def update_users(self, users):
        self.users_list.delete(0, tk.END)
        for user in users:
            if user != self.pseudo:
                self.users_list.insert(tk.END, f"👤 {user}")
                
    def send_message(self):
        if not self.connected:
            return
            
        msg = self.message.get().strip()
        if not msg:
            return
            
        target = "all"
        recipient = None
        
        if self.target_var.get() == "private":
            selection = self.users_list.curselection()
            if not selection:
                messagebox.showwarning("Attention", "Sélectionnez un destinataire pour le message privé")
                return
            recipient = self.users_list.get(selection[0]).replace("👤 ", "")
            target = recipient
            
        try:
            self.socket.send(json.dumps({
                "type": "chat",
                "message": msg,
                "target": target
            }).encode())
            
            self.message.delete(0, tk.END)
            
        except Exception as e:
            self.disconnect()
            messagebox.showerror("Erreur", "Message non envoyé")
            
    def run(self):
        self.root.protocol("WM_DELETE_WINDOW", self.disconnect)
        self.root.mainloop()

if __name__ == "__main__":
    app = ChatClient()
    app.run()