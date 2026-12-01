import numpy as np
import pandas as pd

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
import matplotlib.pyplot as plt

wamp_threshold = [0.01,0.05,0.1,0.5,1,2,5,10]
ssc_threshold  = [0.01,0.05,0.1,0.5,1,2,5,10]

# names and classifiers could and probably should be made into the same list but the example that sklearn has does it like this so im not bothering
names = [
    "Nearest Neighbors",
    "Linear SVM",
    "RBF SVM",
    "Gaussian Process",
    "Decision Tree",
    "Random Forest",
    "Neural Net",
    "AdaBoost",
    "Naive Bayes",
    "QDA",
]

classifiers = [
    KNeighborsClassifier(3),
    SVC(kernel="linear", C=0.025, random_state=42),
    SVC(gamma=2, C=1, random_state=42),
    GaussianProcessClassifier(1.0 * RBF(1.0), random_state=42),
    DecisionTreeClassifier(max_depth=5, random_state=42),
    RandomForestClassifier(
        max_depth=5, n_estimators=10, max_features=1, random_state=42
    ),
    MLPClassifier(alpha=1, max_iter=1000, random_state=42),
    AdaBoostClassifier(random_state=42),
    GaussianNB(),
    QuadraticDiscriminantAnalysis(reg_param=0.1),
]


fs = 500
windows_ms = 200
window_size = int((fs * windows_ms) / 1000)
step = 50


#loads data
train_df = pd.read_csv(fr"Files\OneDrive_1_1.12.2026\training_data_test1.csv")
test_df = pd.read_csv(fr"Files/OneDrive_1_1.12.2026/training_data_test2.csv")
print("Data loaded")
channels = [f"ch{i}" for i in range(1, 9)]

# Restrict both files to the gestures they share
common = sorted(
    set(train_df["gesture"].unique()) & set(test_df["gesture"].unique())
)
print("keeping gestures:", common, flush=True)
print("Gestures in training data:", sorted(train_df["gesture"].unique()))
print("Gestures in test data:", sorted(test_df["gesture"].unique()))
print("Gestures used:", common)

# After removing gesture they dont share they get placed into data(channel 1-8) as x and labels (which gesture) as y
train_df = train_df[train_df["gesture"].isin(common)]
test_df = test_df[test_df["gesture"].isin(common)]

X_train = train_df[channels].to_numpy()
y_train = train_df["gesture"].to_numpy()
X_test = test_df[channels].to_numpy()
y_test = test_df["gesture"].to_numpy()

train_windows = []
train_window_labels = []
for start in range(0, len(X_train) - window_size +1 , step):
    train_windows.append(X_train[start:start+window_size])
    label = np.bincount(y_train[start:start+window_size]).argmax()
    train_window_labels.append(label)

test_windows = []
test_window_labels = []
for start in range(0, len(X_test) - window_size +1 , step):
    test_windows.append(X_test[start:start+window_size])
    label = np.bincount(y_test[start:start+window_size]).argmax()
    test_window_labels.append(label)

train_windows = np.array(train_windows)
test_windows = np.array(test_windows) 
print("Windows created from data")
# Double checks that there is no unique gestures, could just delete
assert set(np.unique(y_train)) == set(np.unique(y_test)), (
    "Train and test sets contain different gestures"
)

print(f"train samples: {len(y_train)}, test samples: {len(y_test)}\n", flush=True)

GP_SUBSAMPLE = 3000  # Gaussian Process limiter as otherwise its to heavy for my computer

results = {}
confusion_matricies = {}
print("Begin training and validating")
for j in wamp_threshold:
    for i in ssc_threshold:
        train_features = []
        for window in train_windows:
            feat = feature_extraction(window.T, j, i)
            #print(feat.shape)
            train_features.append(feat.flatten())
        x_train = np.array(train_features)
        y_train = np.array(train_window_labels)

        test_features = []
        for window in test_windows:
            feat = feature_extraction(window.T,j,i)
            #print(feat.shape)
            test_features.append(feat.flatten())
        x_test = np.array(test_features)
        y_test = np.array(test_window_labels)



        #loops through the different models 
        for name, model in zip(names, classifiers):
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
            results[(name,j,i)] = score # adds the score of the current classifier to an array
            print(f"  done, test accuracy: {score:.3f}", flush=True)
            y_pred = clf.predict(x_test)
            cm = confusion_matrix(y_test,y_pred)
            confusion_matricies[(name,j,i)] = cm

        # prints the scores in order of highest to lowest
print("\nTest accuracy (trained on all 8 channels):")
for (name,wamp,ssc), score in sorted(results.items(), key=lambda kv: -kv[1]):
      print(f"{name:<20} | WAMP: {wamp:<5} | SSC: {ssc:<5} | Accuracy: {score:.3f}")
print(f"Different configurations tested: {len(results)}")

# Find bedste threshold-kombination for hver model
best_results = {}

for (name, wamp, ssc), score in results.items():
    if name not in best_results or score > best_results[name][0]:
        best_results[name] = (score, wamp, ssc)

# Plot confusion matrix for hver models bedste konfiguration
for name, (score, wamp, ssc) in best_results.items():

    cm = confusion_matricies[(name, wamp, ssc)]

    disp = ConfusionMatrixDisplay(
        confusion_matrix=cm,
        display_labels=common
    )

    disp.plot(cmap="Blues", values_format="d")
    plt.title(
        f"{name}\nWAMP: {wamp}, SSC: {ssc}, Accuracy: {score:.3f}"
    )
    plt.tight_layout()
    plt.show()