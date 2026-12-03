import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold
from sklearn.discriminant_analysis import QuadraticDiscriminantAnalysis
from sklearn.ensemble import AdaBoostClassifier, RandomForestClassifier
from sklearn.gaussian_process import GaussianProcessClassifier
from sklearn.gaussian_process.kernels import RBF
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier
from sklearn.base import clone
from sklearn.utils import resample
from Feature_extraction import feature_extraction
from sklearn.metrics import confusion_matrix, ConfusionMatrixDisplay
from sklearn.metrics import f1_score
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split
from time import perf_counter_ns
wamp_threshold = np.arange(10,20)
ssc_threshold  = np.arange(10,20)
total_start_time = perf_counter_ns()
# names and classifiers could and probably should be made into the same list but the example that sklearn has does it like this so im not bothering
names = [
     "Nearest Neighbors 3, weigths=distance",
    # "Nearest Neighbors 5",
    # "Nearest Neighbors 7",
    # "Nearest Neighbors, weights=distance, Brute-force",
    # "Nearest Neighbors, weights=distance, Ball tree",
    # "Nearest Neighbors, weights=distance, Kd tree",
        
    # "Nearest Neighbors 5.1",
    # "Nearest Neighbors 7.1",
    "Linear SVM",
    "RBF SVM",
    #"Gaussian Process",
     "Decision Tree",
     "Random Forest",
    # "Neural Net",
    # "AdaBoost",
     "Naive Bayes",
    # "QDA",
]
KNeighborsClassifier()
classifiers = [
    KNeighborsClassifier(3, weights='distance'),
    # KNeighborsClassifier(5),
    # KNeighborsClassifier(7),
    # KNeighborsClassifier(3, weights="distance", algorithm='brute'),
    # KNeighborsClassifier(3, weights="distance", algorithm='ball_tree'),
    # KNeighborsClassifier(3, weights="distance", algorithm='kd_tree'),
    # KNeighborsClassifier(5, weights="distance"),
    # KNeighborsClassifier(7, weights="distance"),
    SVC(kernel="linear", C=0.025, random_state=42), 
    SVC(gamma=1, C=1, random_state=42),
    #GaussianProcessClassifier(1.0 * RBF(1.0), random_state=42,
    #optimizer="fmin_l_bfgs_b"),
     DecisionTreeClassifier(max_depth=5, random_state=42),
     RandomForestClassifier(
         max_depth=5, n_estimators=10, max_features=1, random_state=42
     ),
    # MLPClassifier(alpha=1, max_iter=1000, random_state=42),
    # AdaBoostClassifier(random_state=42),
     GaussianNB(),
    # QuadraticDiscriminantAnalysis(reg_param=0.1),
]


fs = 500
windows_ms = 200
window_size = int((fs * windows_ms) / 1000)
step = 50


#loads data
train_df = pd.read_csv(fr"C:\Users\jacob\Desktop\UNI\5. Semester\Projekt\final_2_training_data.csv")
#test_df = pd.read_csv(fr"Files/OneDrive_1_1.12.2026/training_data_test2.csv")
print("Data loaded")
channels = [f"ch{i}" for i in range(1, 9)]

# Restrict both files to the gestures they share
# common = sorted(
#     set(train_df["gesture"].unique()) & set(test_df["gesture"].unique())
# )
# print("keeping gestures:", common, flush=True)
# print("Gestures in training data:", sorted(train_df["gesture"].unique()))
# print("Gestures in test data:", sorted(test_df["gesture"].unique()))
# print("Gestures used:", common)

# After removing gesture they dont share they get placed into data(channel 1-8) as x and labels (which gesture) as y
#train_df = train_df[train_df["gesture"]] #.isin(common)]
#test_df = test_df[test_df["gesture"]] #.isin(common)]

single_user = True
id = [1,2,3,4,5]
x_lst = []
y_lst = []
data = pd.read_csv(fr"C:\Users\jacob\Desktop\UNI\5. Semester\Projekt\final_training_data.csv")
df = pd.DataFrame(data)
for idx in id:
    x = df.loc[(df['participant_id'] == idx) & (df['gesture'] != 0) & (df['gesture'] != 1), ["ch1","ch2","ch3","ch4","ch5","ch6","ch7","ch8"]].to_numpy()
    y = df.loc[(df['participant_id'] == idx) & (df['gesture'] != 0) & (df['gesture'] != 1), "gesture"].to_numpy()
    x_lst.append(x)
    y_lst.append(y)
    

# x_train = train_df[channels].to_numpy()
# y_train = train_df["gesture"].to_numpy()
#X_test = test_df[channels].to_numpy()
#y_test = test_df["gesture"].to_numpy()

# train_windows = []
# train_window_labels = []
# for start in range(0, len(x_train) - window_size +1 , step):
#     train_windows.append(x_train[start:start+window_size])
#     label = np.bincount(y_train[start:start+window_size]).argmax()
#     train_window_labels.append(label)
# Stratified Kfold tries to have the same number of classes in each fold
skf = StratifiedKFold(n_splits=5, random_state=42, shuffle=True)
train_windows = []
train_window_labels = []
for idx, x in enumerate(x_lst):
    y = y_lst[idx]
    for start in range(0, len(x) - window_size +1 , step):
        train_windows.append(x[start:start+window_size])
        label = np.bincount(y[start:start+window_size]).argmax()
        train_window_labels.append(label)


#print(f"Windows created: Train {len(train_windows)}, Test: {len(test_windows)}")
# # Double checks that there is no unique gestures, could just delete
# assert set(np.unique(train_window_labels)) == set(np.unique(test_window_labels)), (
#     "Train and test sets contain different gestures"
# )

#print(f"train windows: {len(train_window_labels)}, test windows: {len(test_window_labels)}\n", flush=True)

GP_SUBSAMPLE = 500  # Gaussian Process limiter as otherwise its to heavy for my computer
train_windows = np.array(train_windows)
train_window_labels = np.array(train_window_labels)
results = {}
confusion_matricies = {}
all_predictions = {}
print("Begin training and validating")
for fold, (train_idx, test_idx) in enumerate(skf.split(train_windows, train_window_labels)):
    X_train, X_test = train_windows[train_idx], train_windows[test_idx]
    Y_train, Y_test = train_window_labels[train_idx], train_window_labels[test_idx]
    for j in wamp_threshold:
        for i in ssc_threshold:
            
            train_features = []
            for window in X_train:
                feat = feature_extraction(window.T, j, i)
                #print(feat.shape)
                train_features.append(feat.flatten())
            x_train = np.array(train_features)
            y_train = np.array(Y_train)

            test_features = []
            for window in X_test:
                feat = feature_extraction(window.T,j,i)
                #print(feat.shape)
                test_features.append(feat.flatten())
            x_test = np.array(test_features)
            y_test = np.array(Y_test)



            #loops through the different models 
            for name, model in zip(names, classifiers):
                start_time = perf_counter_ns()
                print(f"Fitting {name}...", flush=True)
                clf = make_pipeline(StandardScaler(), clone(model))
                # Gaussian is a heavy piece of shit 
                if name == "Gaussian Process" and len(y_train) > GP_SUBSAMPLE:
                    idx = resample(
                        np.arange(len(y_train)),
                        n_samples=GP_SUBSAMPLE,
                        random_state=0,
                        stratify=y_train,
                    )
                    clf.fit(x_train[idx], y_train[idx]) 
                else:
                    clf.fit(x_train, y_train)
                score = clf.score(x_test, y_test) #scores the result and saves it 
                end_time = perf_counter_ns()
                print(f'Time to train: {(end_time - start_time) / 1000000} ms')
                y_pred = clf.predict(x_test)
                key = (name,j,i)
                if key not in all_predictions:
                    all_predictions[key] = {"True": [], "Pred": []}
                all_predictions[key]["True"].extend(y_test)
                all_predictions[key]["Pred"].extend(y_pred)
                


                f1 = f1_score(Y_test, y_pred,average="macro")
                results[(name,j,i, fold)] = (score,f1) # adds the score of the current classifier to an array
                print(f"  done, test accuracy: {score:.3f}, Fold: {fold}, F1 score: {f1:.3f}, WAMP: {j}, SSC: {i}", flush=True)
                cm = confusion_matrix(Y_test,y_pred)
                confusion_matricies[(name,j,i, fold)] = cm
                
                
                


        # prints the scores in order of highest to lowest
print("\nTest accuracy (trained on all 8 channels):")
for (name,wamp,ssc,fold), (score,f1) in sorted(results.items(), key=lambda kv: -kv[1][0]):
      print(f"{name:<20} | Fold: {fold} | WAMP: {wamp:<5} | SSC: {ssc:<5} | Accuracy: {score:.3f} | F1: {f1:.3f}")
print(f"Different configurations tested: {len(results)}")

# Find bedste threshold-kombination for hver model
best_results = {}

for (name, wamp, ssc, fold), (score,f1) in results.items():
    
    scores = []
    f1_scores = []
    for (name2, wamp2, ssc2, fold2), (score2,f12) in results.items():
        if name == name2 and wamp == wamp2 and ssc == ssc2:
            scores.append(score2)
            f1_scores.append(f12)
    scores_mean = np.mean(scores)
    scores_std = np.std(scores)
    f1_mean = np.mean(f1_scores)
    f1_std = np.std(f1_scores) 

    if name not in best_results or scores_mean > best_results[name][0]:
        best_results[name] = (scores_mean, scores_std, f1_mean, f1_std, wamp, ssc)


for key, value in all_predictions.items():
    confusion_matricies[key] = confusion_matrix(value["True"], value["Pred"])

# Plot confusion matrix for hver models bedste konfiguration 
for name, (score, score_std, f1, f1_std, wamp, ssc) in best_results.items():

    cm = confusion_matricies[(name, wamp, ssc)]

    disp = ConfusionMatrixDisplay(
        confusion_matrix=cm,
        display_labels=sorted(train_df["gesture"].unique())
    )
    plt.figure()
    disp.plot(cmap="Blues", values_format="d")
    plt.title(
        f"{name}\n WAMP: {wamp}, SSC: {ssc}, Accuracy: {score:.3f} ± {scores_std:.3f} , F1: {f1:.3f} ± {f1_std:.3f}"
    )
    plt.tight_layout()
total_end_time = perf_counter_ns()
print(fr"Total training time: {(total_end_time - total_start_time) / 1e9} s")
plt.show()