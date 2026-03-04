import json
import socket
import threading
import tkinter as tk
from datetime import datetime
from tkinter import scrolledtext, ttk

class ChatServer:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("☁️ Serveur Chat - WiFi/Local")
        self.root.geometry("650x450")
        self.root.configure(bg='#2b2b2b')
        
        self.clients = {}  # pseudo -> socket
        self.running = False
        self.setup_ui()
        
    def get_local_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            return "127.0.0.1"
        
    def setup_ui(self):
        # Style
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('TButton', background='#404040', foreground='white', borderwidth=0)
        style.configure('TLabel', background='#2b2b2b', foreground='white')
        style.configure('TFrame', background='#2b2b2b')
        style.configure('TEntry', fieldbackground='#404040', foreground='white')
        
        # Frame contrôle
        control = ttk.Frame(self.root, padding=10)
        control.pack(fill=tk.X)
        
        ttk.Label(control, text="📌 Port:").pack(side=tk.LEFT)
        self.port_entry = ttk.Entry(control, width=10)
        self.port_entry.insert(0, "5000")
        self.port_entry.pack(side=tk.LEFT, padx=5)
        
        self.start_btn = ttk.Button(control, text="🚀 Démarrer", command=self.start_server)
        self.start_btn.pack(side=tk.LEFT, padx=5)
        
        self.stop_btn = ttk.Button(control, text="⛔ Arrêter", command=self.stop_server, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT)
        
        # IP Info
        self.ip_label = ttk.Label(control, text="")
        self.ip_label.pack(side=tk.RIGHT, padx=10)
        
        self.status = ttk.Label(control, text="⚫ Hors ligne")
        self.status.pack(side=tk.RIGHT, padx=10)
        
        # Liste clients
        ttk.Label(self.root, text="👥 Clients connectés:").pack(anchor=tk.W, padx=10)
        self.clients_list = tk.Listbox(self.root, height=5, bg='#404040', fg='white')
        self.clients_list.pack(fill=tk.X, padx=10, pady=5)
        
        # Logs
        ttk.Label(self.root, text="📋 Journal:").pack(anchor=tk.W, padx=10)
        self.log = scrolledtext.ScrolledText(self.root, height=12, bg='#1e1e1e', fg='#00ff00')
        self.log.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
    def log_message(self, msg):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log.insert(tk.END, f"[{timestamp}] {msg}\n")
        self.log.see(tk.END)
        
    def start_server(self):
        try:
            port = int(self.port_entry.get())
            self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server.bind(("0.0.0.0", port))
            self.server.listen(10)
            self.running = True
            
            local_ip = self.get_local_ip()
            self.start_btn.config(state=tk.DISABLED)
            self.stop_btn.config(state=tk.NORMAL)
            self.status.config(text="🟢 En ligne")
            self.ip_label.config(text=f"🌐 IP: {local_ip}:{port}")
            
            self.log_message(f"✅ Serveur démarré sur port {port}")
            self.log_message(f"📡 Local: 127.0.0.1:{port}")
            self.log_message(f"📡 WiFi: {local_ip}:{port}")
            
            threading.Thread(target=self.accept_clients, daemon=True).start()
            
        except Exception as e:
            self.log_message(f"❌ Erreur: {e}")
            
    def stop_server(self):
        self.running = False
        if hasattr(self, 'server'):
            self.server.close()
        
        for sock in self.clients.values():
            try: sock.close()
            except: pass
        self.clients.clear()
        
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        self.status.config(text="⚫ Hors ligne")
        self.ip_label.config(text="")
        self.clients_list.delete(0, tk.END)
        self.log_message("⛔ Serveur arrêté")
        
    def accept_clients(self):
        while self.running:
            try:
                client, addr = self.server.accept()
                threading.Thread(target=self.handle_client, args=(client, addr), daemon=True).start()
            except:
                break
                
    def broadcast_clients_list(self):
        users = list(self.clients.keys())
        message = json.dumps({"type": "clients", "users": users})
        for sock in list(self.clients.values()):
            try:
                sock.send(message.encode())
            except:
                pass
                
    def send_private_message(self, sender, recipient, message):
        """Envoie un message privé à un destinataire spécifique"""
        if recipient in self.clients:
            try:
                self.clients[recipient].send(json.dumps({
                    "type": "private",
                    "sender": sender,
                    "message": message,
                    "time": datetime.now().strftime("%H:%M")
                }).encode())
                return True
            except:
                return False
        return False
    
    def broadcast_to_all(self, sender, message):
        """Envoie un message à tous les clients connectés"""
        for pseudo, sock in list(self.clients.items()):
            try:
                sock.send(json.dumps({
                    "type": "broadcast",
                    "sender": sender,
                    "message": message,
                    "time": datetime.now().strftime("%H:%M")
                }).encode())
            except:
                pass
                
    def handle_client(self, client, addr):
        pseudo = None
        try:
            data = client.recv(1024).decode()
            pseudo = json.loads(data).get("pseudo")
            
            if not pseudo or pseudo in self.clients:
                client.send(json.dumps({"type": "error", "message": "Pseudo déjà pris"}).encode())
                client.close()
                return
                
            self.clients[pseudo] = client
            self.log_message(f"✅ {pseudo} connecté depuis {addr[0]}")
            
            self.root.after(0, lambda: self.clients_list.insert(tk.END, pseudo))
            client.send(json.dumps({"type": "ok"}).encode())
            self.broadcast_clients_list()
            
            while self.running:
                try:
                    data = client.recv(4096).decode()
                    if not data:
                        break
                        
                    msg = json.loads(data)
                    
                    if msg.get("type") == "chat":
                        message = msg.get("message", "")
                        target = msg.get("target", "all")  # "all" ou nom du destinataire
                        
                        if target == "all":
                            # Message pour tout le monde
                            self.log_message(f"📢 {pseudo} (broadcast): {message}")
                            self.broadcast_to_all(pseudo, message)
                        else:
                            # Message privé
                            self.log_message(f"🔒 {pseudo} -> {target}: {message}")
                            
                            # Envoyer au destinataire
                            success = self.send_private_message(pseudo, target, message)
                            
                            # Confirmer à l'expéditeur que le message a été envoyé
                            if success:
                                client.send(json.dumps({
                                    "type": "private_sent",
                                    "recipient": target,
                                    "message": message,
                                    "time": datetime.now().strftime("%H:%M")
                                }).encode())
                            else:
                                client.send(json.dumps({
                                    "type": "error",
                                    "message": f"Impossible d'envoyer à {target}"
                                }).encode())
                except:
                    break
                    
        except Exception as e:
            self.log_message(f"⚠️ Erreur {pseudo}: {e}")
        finally:
            if pseudo and pseudo in self.clients:
                del self.clients[pseudo]
                self.log_message(f"❌ {pseudo} déconnecté")
                self.root.after(0, self.update_clients_list)
                self.broadcast_clients_list()
            client.close()
            
    def update_clients_list(self):
        self.clients_list.delete(0, tk.END)
        for pseudo in self.clients:
            self.clients_list.insert(tk.END, pseudo)
            
    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    app = ChatServer()
    app.run()