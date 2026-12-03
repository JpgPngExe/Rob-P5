import pandas as pd
import numpy as np
import joblib
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score
from Feature_extraction import feature_extraction
from sklearn.metrics import confusion_matrix, classification_report
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import os


single_user = True
id = [5]
x_lst = []
y_lst = []
def read_data(data):

    df = pd.DataFrame(data)
    for idx in id:
        x = df.loc[(df['participant_id'] == idx) & (df['gesture'] != 0) & (df['gesture'] != 1), ["ch1","ch2","ch3","ch4","ch5","ch6","ch7","ch8"]].to_numpy()
        y = df.loc[(df['participant_id'] == idx) & (df['gesture'] != 0) & (df['gesture'] != 1), "gesture"].to_numpy()
        x_lst.append(x)
        y_lst.append(y)
    

fs = 500
windows_ms = 200
window_size = int((fs * windows_ms) / 1000)
step = 50

data = pd.read_csv(fr"C:\Users\jacob\Desktop\UNI\5. Semester\Projekt\final_training_data.csv")
read_data(data)
windows = []
window_labels = []
for idx, x in enumerate(x_lst):
    y = y_lst[idx]
    for start in range(0, len(x) - window_size +1 , step):
        windows.append(x[start:start+window_size])
        label = np.bincount(y[start:start+window_size]).argmax()
        window_labels.append(label)

windows = np.array(windows)

features = []
for window in windows:
    # print(f"Processing window with shape: {window.shape}")
    feat = feature_extraction(window.T,15,17)
    # print("Feature shape: ",feat.shape)
    features.append(feat.flatten())
x = np.array(features)
y = np.array(window_labels)

print("X:", x.shape)
print("y:", y.shape)
print(f"Number of windows: {len(windows)}")
print(f"Feature shape: {x.shape}")



model = make_pipeline(StandardScaler(), KNeighborsClassifier(3,weights="distance"))


model.fit(x, y)
# test_data = pd.read_csv("training_data_test2.csv")
# test_x, test_y = read_data(test_data)
# test_windows = []
# test_labels = []
# for start in range(0, len(test_x) - window_size +1 , step):
#     test_windows.append(test_x[start:start+window_size])
#     label = np.bincount(test_y[start:start+window_size]).argmax()
#     test_labels.append(label)
# test_windows = np.array(test_windows)

# test_features = []

# for window in test_windows:
#     test_feat = feature_extraction(window.T,15,17)
#     #print(feat.shape)
#     test_features.append(test_feat.flatten())
# x_test = np.array(test_features)
# y_test = np.array(test_labels)


# predictions = model.predict(x_test)
# accuracy = accuracy_score(y_test,predictions)
# print("Accuracy:", accuracy)
print("Classes:", model.classes_)
# print(confusion_matrix(y_test, predictions))
# print(classification_report(y_test, predictions))

def get_filename(path, filename):
    name, extension = os.path.splitext(filename)

    counter = 1
    new_filename = os.path.join(path, filename)

    while os.path.exists(new_filename):
        new_filename = os.path.join(path, f"{name}_{counter}{extension}")
        counter += 1

    return new_filename

path = fr"C:\Users\jacob\Documents\GitHub\Rob-P5\ros2_ws\src\exoskeleton\ML models"

if single_user:
    filename = f"gesture_model_id_{id}.pkl"
else:
    filename = "gesture_model.pkl"

save_path = get_filename(path, filename)

joblib.dump(model, save_path)

print(f"Model saved as: {save_path}")