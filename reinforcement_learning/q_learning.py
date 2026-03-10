import random

# 1. 迷宫地图 (S:起点, W:墙, E:终点)
# [S, 0, 0, 0]
# [1, 1, 0, 1]
# [0, 0, 0, 0]
# [1, 1, 1, E]
MAZE = [
    [0, 0, 0, 0],
    [1, 1, 0, 1],
    [0, 0, 0, 0],
    [1, 1, 1, 9]
]
SIZE = 4
ACTIONS = ['up', 'down', 'left', 'right']
ACTION_MAP = {'up': (-1, 0), 'down': (1, 0), 'left': (0, -1), 'right': (0, 1)}

# 2. 初始化 Q-Table: {(row, col): [up, down, left, right]}
q_table = {}
for r in range(SIZE):
    for c in range(SIZE):
        q_table[(r, c)] = [0.0] * 4

# 超参数
ALPHA = 0.1   # 学习率
GAMMA = 0.9   # 折扣因子
EPSILON = 0.9 # 探索率

def get_next_state(r, c, action_idx):
    dr, dc = ACTION_MAP[ACTIONS[action_idx]]
    nr, nc = r + dr, c + dc
    
    # 检查是否出界或撞墙
    if 0 <= nr < SIZE and 0 <= nc < SIZE and MAZE[nr][nc] != 1:
        return (nr, nc), -1 if MAZE[nr][nc] == 0 else 100
    else:
        return (r, c), -10  # 原地不动并惩罚

# 3. 训练过程
# 3. 训练过程
max_episodes = 1000  # 最大训练次数
consecutive_stable = 0  # 连续稳定次数
stable_threshold = 10  # 稳定阈值（连续10次无显著变化）
reward_history = []  # 记录每轮奖励
min_reward_change = 0.1  # 最小奖励变化阈值

for episode in range(max_episodes):
    state = (0, 0)  # 从起点出发
    total_reward = 0  # 记录当前episode的总奖励
    
    while MAZE[state[0]][state[1]] != 9:
        # 选择动作 (Epsilon-Greedy)
        if random.random() > EPSILON:
            action_idx = random.randint(0, 3)
        else:
            action_idx = q_table[state].index(max(q_table[state]))
            
        next_state, reward = get_next_state(state[0], state[1], action_idx)
        total_reward += reward
        
        # Q-Learning 核心更新公式
        old_q = q_table[state][action_idx]
        next_max_q = max(q_table[next_state])
        q_table[state][action_idx] = old_q + ALPHA * (reward + GAMMA * next_max_q - old_q)
        
        state = next_state
    
    # 记录总奖励
    reward_history.append(total_reward)
    
    # 检查是否收敛
    if len(reward_history) > 1:
        reward_change = abs(reward_history[-1] - reward_history[-2])
        if reward_change < min_reward_change:
            consecutive_stable += 1
        else:
            consecutive_stable = 0
        
        # 如果连续稳定次数达到阈值，停止训练
        if consecutive_stable >= stable_threshold:
            print(f"训练在第 {episode+1} 轮收敛，提前停止")
            break

print(f"训练完成，共进行 {episode+1} 轮")

# 打印 Q-Table
print("Q-Table:")
for state in q_table:
    print(f"{state}: {q_table[state]}")

# 4. 展示训练结果：从起点开始的最优路径
print("训练完成！最优路径规划：")
curr = (0, 0)
path = [curr]
while MAZE[curr[0]][curr[1]] != 9:
    best_action_idx = q_table[curr].index(max(q_table[curr]))
    dr, dc = ACTION_MAP[ACTIONS[best_action_idx]]
    curr = (curr[0] + dr, curr[1] + dc)
    path.append(curr)
print(" -> ".join(str(p) for p in path))