# -*- coding: utf-8 -*-
"""
智审云筑 - Flask 服务入口（Gunicorn 可启动）
=============================================
启动：python -m app.server  (或 gunicorn app.server:app)
"""
from flask import Flask, jsonify
from flask_cors import CORS

from app import config, db
from app.routes.review_api import review_api
from app.routes.kb_api import kb_api
from app.routes.qa_api import qa_api
from app.routes.admin_api import admin_api


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = config.SECRET_KEY
    CORS(app, supports_credentials=True)

    # 初始化数据库
    db.init_db()

    # 注册蓝图
    app.register_blueprint(review_api)
    app.register_blueprint(kb_api)
    app.register_blueprint(qa_api)
    app.register_blueprint(admin_api)

    @app.route("/api/health", methods=["GET"])
    def health():
        return jsonify({
            "ok": True,
            "service": "zhiyun-review",
            "llm_provider": config.LLM_PROVIDER,
            "embedding_provider": config.EMBEDDING_PROVIDER,
            "kb_chunks": db.count_kb_chunks(),
            "time": db.now(),
        })

    @app.route("/", methods=["GET"])
    def index():
        return jsonify({
            "service": "智审云筑 - 建筑文档RAG智能审查系统",
            "docs": [
                "POST /api/review/upload 上传待审文档",
                "POST /api/review/start 发起审查",
                "GET  /api/review/status/{task_id} 进度查询",
                "GET  /api/review/result/{task_id} 结果",
                "POST /api/review/feedback 四色复核反馈",
                "POST /api/kb/upload 规范入库",
                "GET  /api/kb/search?text= 条文检索",
                "POST /api/qa/ask AI答疑(溯源)",
                "POST /api/admin/login 登录",
                "GET  /api/admin/stats 系统统计",
            ],
        })

    return app


app = create_app()

if __name__ == "__main__":
    print(f"[智审云筑] Flask 启动于 http://{config.FLASK_HOST}:{config.FLASK_PORT}")
    print(f"[智审云筑] LLM Provider = {config.LLM_PROVIDER} | Embedding = {config.EMBEDDING_PROVIDER}")
    app.run(host=config.FLASK_HOST, port=config.FLASK_PORT, debug=False, threaded=True)
