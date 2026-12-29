# -*- coding: utf-8 -*-
"""多线程本地静态服务器（避免多 iframe 并发把单线程 http.server 打爆致 ERR_CONNECTION_RESET）。"""
import http.server
import socketserver
import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
socketserver.ThreadingTCPServer.allow_reuse_address = True
with socketserver.ThreadingTCPServer(("127.0.0.1", 8001), http.server.SimpleHTTPRequestHandler) as httpd:
    httpd.serve_forever()