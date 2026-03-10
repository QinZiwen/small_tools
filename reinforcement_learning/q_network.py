import random

# --- 1. 定义极其简单的线性神经元 ---
class QNetwork:
    def __init__(self):
        # 两个动作：0 (左), 1 (右)
        # 为每个动作初始化权重 w 和偏置 b
        self.weights = [random.uniform(-1, 1), random.uniform(-1, 1)]
        self.bias = [0.0, 0.0]
        self.lr = 0.01  # 学习率

    def predict(self, state):
        """预测当前状态下两个动作的 Q 值 (Q = w*s + b)"""
        q_left = self.weights[0] * state + self.bias[0]
        q_right = self.weights[1] * state + self.bias[1]
        return [q_left, q_right]

    def update(self, state, action, target_q):
        """执行梯度下降更新参数"""
        # 预测当前的 Q 值
        prediction = self.weights[action] * state + self.bias[action]
        # 计算误差
        error = prediction - target_q
        
        # 根据梯度更新参数: w = w - lr * error * input
        self.weights[action] -= self.lr * error * state
        self.bias[action] -= self.lr * error

# --- 2. 模拟环境 ---
def get_reward(state):
    # 如果接近 10，给大奖励
    return 10.0 if state >= 9.5 else -0.1

# --- 3. 训练过程 ---
model = QNetwork()
GAMMA = 0.9
EPSILON = 0.2 # 探索率

for episode in range(1000):
    state = random.uniform(0, 8) # 随机起始点
    
    for step in range(10): # 每个回合走10步
        # 选择动作 (Epsilon-Greedy)
        q_values = model.predict(state)
        if random.random() < EPSILON:
            action = random.randint(0, 1)
        else:
            action = 0 if q_values[0] > q_values[1] else 1
            
        # 执行动作
        next_state = state + 1 if action == 1 else state - 1
        next_state = max(0, min(10, next_state)) # 边界限制
        reward = get_reward(next_state)
        
        # 计算 Target Q (核心公式)
        next_q_values = model.predict(next_state)
        target_q = reward + GAMMA * max(next_q_values)
        
        # 更新网络 (这就是“泛化”发生的地方)
        model.update(state, action, target_q)
        
        state = next_state

# --- 4. 验证泛化性 ---
test_state = 5.37821 # 这是一个训练时极大概率没出现过的精确浮点数
prediction = model.predict(test_state)
action = "右" if prediction[1] > prediction[0] else "左"

print(f"新环境测试：在位置 {test_state} 时")
print(f"预测 Q 值: 左={prediction[0]:.2f}, 右={prediction[1]:.2f}")
print(f"智能体决定向【{action}】走，因为它预测那边价值更高。")