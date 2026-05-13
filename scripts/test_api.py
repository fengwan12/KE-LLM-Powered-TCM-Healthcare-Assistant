import requests

# 后端接口地址（和你的服务地址一致）
API_URL = "http://127.0.0.1:8000/api/ask_zhongyi"
# 要测试的中医问题
TEST_QUESTION = "脾胃虚弱怎么食疗调理"  # 可换成你的问题，比如"失眠怎么中医调理"

# 构造请求数据
data = {
    "question": TEST_QUESTION
}

try:
    # 调用接口
    response = requests.post(API_URL, json=data)
    # 打印结果
    print("✅ 接口响应状态码：", response.status_code)
    print("✅ 接口返回结果：")
    print(response.json())  # 显示完整回答
except Exception as e:
    print("❌ 调用失败：", str(e))