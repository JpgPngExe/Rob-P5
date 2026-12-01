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
    QuadraticDiscriminantAnalysis(),
]

#loads data
train_df = pd.read_csv("training_data_test1.csv")
test_df = pd.read_csv("training_data_test2.csv")

channels = [f"ch{i}" for i in range(1, 9)]

# Restrict both files to the gestures they share
common = sorted(
    set(train_df["gesture"].unique()) & set(test_df["gesture"].unique())
)
print("keeping gestures:", common, flush=True)

# After removing gesture they dont share they get placed into data(channel 1-8) as x and labels (which gesture) as y
train_df = train_df[train_df["gesture"].isin(common)]
test_df = test_df[test_df["gesture"].isin(common)]

X_train = train_df[channels].to_numpy()
y_train = train_df["gesture"].to_numpy()
X_test = test_df[channels].to_numpy()
y_test = test_df["gesture"].to_numpy()

# Double checks that there is no unique gestures, could just delete
assert set(np.unique(y_train)) == set(np.unique(y_test)), (
    "Train and test sets contain different gestures"
)

print(f"train samples: {len(y_train)}, test samples: {len(y_test)}\n", flush=True)

GP_SUBSAMPLE = 3000  # Gaussian Process limiter as otherwise its to heavy for my computer

results = {}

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
        clf.fit(X_train[idx], y_train[idx])
    else:
        clf.fit(X_train, y_train)
    score = clf.score(X_test, y_test) #scores the result and saves it 
    results[name] = score # adds the score of the current classifier to an array
    print(f"  done, test accuracy: {score:.3f}", flush=True)

# prints the scores in order of highest to lowest
print("\nTest accuracy (trained on all 8 channels):")
for name, score in sorted(results.items(), key=lambda kv: -kv[1]):
    print(f"  {name:<20} {score:.3f}")
