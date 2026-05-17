import pickle
import pandas as pd
import joblib
# 模型与缩放器文件路径
ods = ["OD","2OD","3OD","4OD","5OD","6OD","7OD","8OD","9OD","10OD"]
for od in ods:
    MODEL_PATH = f'all_models/random_forest_model_24_{od}_10_features_RandomizedSearchCV_traffic_assignment.pkl'
    X_SCALER_PATH = f"scalers/X_scaler_{od}_10_features_new_traffic_assignment.pkl"
    Y_SCALER_PATH = f"scalers/y_scaler_{od}_10_features_new_traffic_assignment.pkl"

    DATA_PATH = 'data/数据_0307.xlsx'
    SHEET_NAME = 'Sheet3'

    FEATURES = [
        'Average degree', 'Clustering coefficient', 'Pearson degree correlation',
         'Efficiency', 'Transitivity','Density','Characteristic path length',
         'Average node strength','Average speed limit' ,'Average capacity',f'Normalized carbon emissions_{od}'
    ]
    TARGET = f'Normalized carbon emissions_{od}'

    # 加载模型和缩放器
    def load_pickle(path):
        with open(path, 'rb') as f:
            return joblib.load(f)

    model = load_pickle(MODEL_PATH)
    X_scaler = load_pickle(X_SCALER_PATH)
    # print(X_scaler.feature_names_in_)

    y_scaler = load_pickle(Y_SCALER_PATH)

    # 读取并预处理数据
    df = pd.read_excel(DATA_PATH, sheet_name=SHEET_NAME)
    df = df[FEATURES]
    X = df.drop(columns=TARGET)
    X_scaled = pd.DataFrame(X_scaler.transform(X), columns=X.columns)

    # 模型预测与反归一化
    preds = model.predict(X_scaled).reshape(-1, 1)
    y_pred_original = y_scaler.inverse_transform(preds)

    # 输出预测结果
    print(y_pred_original[0])