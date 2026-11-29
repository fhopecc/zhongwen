# 函數：凡給一個問題會給出一個答案者。
# f(x) = 2x + 1
# 上式陳述函數 f 輸入問題 x 會輸出答案 2x + 1。

# 標記資料係將每個問題標記答案之一組資料，
# 如以下係模型 f(x) = 2x，在 x = 1 至 100 的標記資料：

T = [(x, 2*x) for x in range(1, 101)]

# 模型：具有參數的函數族，
# 如 m(x) = ax + b，
# a 及 b 即模型 m 的參數，
# 監督式學習係運用一組標記資料訓練，
# 得出一組具體模型參數建構出能答對大部分之問題之目標函數。

# 擬合係目標函數回答驗證問題之正確率，
# 欠擬合係目標函數回答驗證問題正確率低。

# 泛化係目標函數回答未見過之訓練問題之正確率，
# 過擬合係目標函數回答驗證問題正確率高，但測試問題正確率低。

# 損失函數是

# 輸入標記資料及損失函數
# L(a) = sum( (f(x)-y)^2 )/2n
#      = sum( (ax -y)^2 ) /2n
# D((ax-y)^2, a) = 2(ax-y)x
# D(L, a) = sum((ax-y)x)/n

# x y
# 1 2
# 2 4
# 3 6
# w_(t+1) = w_t - n*d(L(w_t))
n = len(T)
eta = 0.0001
a = 0
rs = [(0, a)]
for i in range(1, 1000):
    DL_a = sum((a*x-y)*x for x, y in T)/n
    a = a - eta*DL_a
    rs.append((i, a))
from tabulate import tabulate
print(tabulate(rs, headers=['epoch', 'a']))
