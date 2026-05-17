#!/bin/bash

# CEX 搬砖套利程序启动脚本
# 用法: ./start.sh [start|stop|restart|status|logs]

# 获取脚本所在目录的父目录（项目根目录）
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

# 配置
APP_NAME="arbitrage"
PID_FILE="$PROJECT_DIR/logs/${APP_NAME}.pid"
LOG_FILE="$PROJECT_DIR/logs/${APP_NAME}.log"
MAIN_PY="$PROJECT_DIR/main.py"

# 虚拟环境路径（优先使用 venv，其次 .venv）
if [ -d "$PROJECT_DIR/venv" ]; then
    VENV_PYTHON="$PROJECT_DIR/venv/bin/python"
elif [ -d "$PROJECT_DIR/.venv" ]; then
    VENV_PYTHON="$PROJECT_DIR/.venv/bin/python"
else
    VENV_PYTHON="python3"
fi

# 确保日志目录存在
mkdir -p "$PROJECT_DIR/logs"

# 检查程序是否运行
is_running() {
    if [ -f "$PID_FILE" ]; then
        pid=$(cat "$PID_FILE")
        if ps -p "$pid" > /dev/null 2>&1; then
            return 0
        fi
    fi
    return 1
}

# 启动程序
start() {
    if is_running; then
        echo "程序已在运行中 (PID: $(cat $PID_FILE))"
        return 1
    fi

    echo "正在启动 $APP_NAME..."

    # 切换到项目目录
    cd "$PROJECT_DIR"

    # 使用 nohup 后台启动
    nohup $VENV_PYTHON "$MAIN_PY" >> "$LOG_FILE" 2>&1 &

    # 保存 PID
    echo $! > "$PID_FILE"

    sleep 1

    if is_running; then
        echo "启动成功 (PID: $(cat $PID_FILE))"
        echo "日志文件: $LOG_FILE"
        echo "查看日志: tail -f $LOG_FILE"
    else
        echo "启动失败，请检查日志: $LOG_FILE"
        return 1
    fi
}

# 停止程序
stop() {
    if ! is_running; then
        echo "程序未运行"
        [ -f "$PID_FILE" ] && rm -f "$PID_FILE"
        return 0
    fi

    pid=$(cat "$PID_FILE")
    echo "正在停止 $APP_NAME (PID: $pid)..."

    # 发送 SIGTERM 信号
    kill "$pid" 2>/dev/null

    # 等待进程结束
    for i in {1..10}; do
        if ! ps -p "$pid" > /dev/null 2>&1; then
            echo "已停止"
            rm -f "$PID_FILE"
            return 0
        fi
        sleep 1
    done

    # 强制杀死进程
    echo "进程未响应，强制终止..."
    kill -9 "$pid" 2>/dev/null
    rm -f "$PID_FILE"
    echo "已强制停止"
}

# 重启程序
restart() {
    stop
    sleep 2
    start
}

# 查看状态
status() {
    if is_running; then
        pid=$(cat "$PID_FILE")
        echo "$APP_NAME 正在运行 (PID: $pid)"
        # 显示进程信息
        ps -p "$pid" -o pid,ppid,%cpu,%mem,etime,cmd 2>/dev/null
    else
        echo "$APP_NAME 未运行"
        [ -f "$PID_FILE" ] && echo "存在残留 PID 文件，请清理"
    fi
}

# 查看日志
logs() {
    if [ -f "$LOG_FILE" ]; then
        tail -f "$LOG_FILE"
    else
        echo "日志文件不存在: $LOG_FILE"
    fi
}

# 主入口
case "${1:-start}" in
    start)
        start
        ;;
    stop)
        stop
        ;;
    restart)
        restart
        ;;
    status)
        status
        ;;
    logs)
        logs
        ;;
    *)
        echo "用法: $0 {start|stop|restart|status|logs}"
        exit 1
        ;;
esac
