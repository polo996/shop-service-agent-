-- ============================================================
-- 客服系统 — 数据库初始化脚本
-- 支持 MySQL 8.0+
-- ============================================================

-- 创建数据库
CREATE DATABASE IF NOT EXISTS kefu
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE kefu;

-- ============================================================
-- 1. 用户表
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    phone VARCHAR(20) UNIQUE COMMENT '手机号（与email至少填一个）',
    email VARCHAR(120) UNIQUE COMMENT '邮箱（与phone至少填一个）',
    password_hash VARCHAR(255) NOT NULL COMMENT 'bcrypt密码哈希',
    nickname VARCHAR(50) DEFAULT '用户' COMMENT '用户昵称',
    avatar_url VARCHAR(500) DEFAULT '' COMMENT '头像URL',
    daily_question_count INT DEFAULT 0 COMMENT '当日提问次数',
    last_question_date DATE COMMENT '上次提问日期（跨天重置）',
    is_admin BOOLEAN DEFAULT FALSE COMMENT '是否管理员',
    is_active BOOLEAN DEFAULT TRUE COMMENT '账号是否激活',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '注册时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户表';

-- ============================================================
-- 2. 知识库表
-- ============================================================
CREATE TABLE IF NOT EXISTS knowledge_bases (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL COMMENT '知识库名称',
    description TEXT COMMENT '描述',
    embedding_model VARCHAR(100) DEFAULT 'text2vec-base-chinese' COMMENT '嵌入模型名',
    collection_name VARCHAR(100) UNIQUE NOT NULL COMMENT 'ChromaDB collection名称',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='知识库表';

-- ============================================================
-- 3. 会话表
-- ============================================================
CREATE TABLE IF NOT EXISTS sessions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_uid VARCHAR(32) UNIQUE NOT NULL COMMENT '会话唯一标识',
    user_id INT NOT NULL COMMENT '所属用户ID',
    title VARCHAR(200) DEFAULT '新对话' COMMENT '会话标题',
    knowledge_base_id INT COMMENT '关联知识库ID',
    status VARCHAR(20) DEFAULT 'active' COMMENT 'active/closed',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后活跃时间',
    INDEX idx_user_id (user_id),
    INDEX idx_session_uid (session_uid),
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (knowledge_base_id) REFERENCES knowledge_bases(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='对话会话表';

-- ============================================================
-- 4. 消息表
-- ============================================================
CREATE TABLE IF NOT EXISTS messages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT NOT NULL COMMENT '所属会话ID',
    user_id INT NOT NULL COMMENT '发送者ID',
    role VARCHAR(20) NOT NULL COMMENT 'user/assistant/system',
    content TEXT NOT NULL COMMENT '消息内容',
    intent VARCHAR(50) COMMENT '意图分类',
    sources JSON COMMENT '知识来源引用',
    feedback VARCHAR(20) COMMENT 'like/dislike',
    feedback_text TEXT COMMENT '反馈文字说明',
    follow_up_questions JSON COMMENT '追问建议列表',
    response_time_ms INT COMMENT 'AI响应耗时（毫秒）',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    INDEX idx_session_id (session_id),
    INDEX idx_user_id (user_id),
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='消息记录表';

-- ============================================================
-- 5. 文档表
-- ============================================================
CREATE TABLE IF NOT EXISTS documents (
    id INT AUTO_INCREMENT PRIMARY KEY,
    knowledge_base_id INT NOT NULL COMMENT '所属知识库ID',
    filename VARCHAR(255) NOT NULL COMMENT '文件名',
    file_type VARCHAR(10) NOT NULL COMMENT 'txt/md/pdf',
    file_size BIGINT DEFAULT 0 COMMENT '文件大小（字节）',
    file_path VARCHAR(500) DEFAULT '' COMMENT '存储路径',
    status VARCHAR(20) DEFAULT 'processing' COMMENT 'processing/ready/failed',
    chunk_count INT DEFAULT 0 COMMENT '切片数量',
    error_message TEXT COMMENT '错误信息',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '上传时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_kb_id (knowledge_base_id),
    FOREIGN KEY (knowledge_base_id) REFERENCES knowledge_bases(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='知识库文档表';

-- ============================================================
-- 初始数据
-- ============================================================

-- 创建默认知识库
INSERT INTO knowledge_bases (name, description, collection_name)
VALUES ('默认知识库', '系统默认知识库，包含店铺常见问题', 'kb_default');
