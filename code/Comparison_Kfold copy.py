import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold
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
from datetime import datetime
wamp_threshold = np.arange(1,120)
ssc_threshold  = np.arange(1,120)
total_start_time = perf_counter_ns()
from tqdm import tqdm
# names and classifiers could and probably should be made into the same list but the example that sklearn has does it like this so im not bothering

names = [
     "Nearest Neighbors 3.1",
    # "Nearest Neighbors 5",
    # "Nearest Neighbors 7",
    # "Nearest Neighbors, weights=distance, Brute-force",
    # "Nearest Neighbors, weights=distance, Ball tree",
    # "Nearest Neighbors, weights=distance, Kd tree",
        
    # "Nearest Neighbors 5.1",
    # "Nearest Neighbors 7.1",
    "Linear SVM",
    #"RBF SVM",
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
    KNeighborsClassifier(3, weights='distance', n_jobs=-1),
    # KNeighborsClassifier(5),
    # KNeighborsClassifier(7),
    # KNeighborsClassifier(3, weights="distance", algorithm='brute'),
    # KNeighborsClassifier(3, weights="distance", algorithm='ball_tree'),
    # KNeighborsClassifier(3, weights="distance", algorithm='kd_tree'),
    # KNeighborsClassifier(5, weights="distance", n_jobs=-1),
    # KNeighborsClassifier(7, weights="distance", n_jobs=-1),
    SVC(kernel="linear", C=0.025, random_state=42), 
    #SVC(gamma=1, C=1, random_state=42),
    #GaussianProcessClassifier(1.0 * RBF(1.0), random_state=42,
    #optimizer="fmin_l_bfgs_b"),
    DecisionTreeClassifier(max_depth=5, random_state=42),
     RandomForestClassifier(
         max_depth=5, n_estimators=10, max_features=1, random_state=42, n_jobs=-1
     ),
    # MLPClassifier(alpha=1, max_iter=1000, random_state=42),
    # AdaBoostClassifier(random_state=42),
    GaussianNB(),
    # QuadraticDiscriminantAnalysis(reg_param=0.1),
]
number_of_folds = 5
number_of_combinations = len(wamp_threshold) * len(ssc_threshold) * len(names) * number_of_folds
current_combination_number = 1
print("Total number of combinations: ", number_of_combinations)
fs = 500
windows_ms = 200
window_size = int((fs * windows_ms) / 1000)
step = 50
channels = [f"ch{i}" for i in range(1, 9)]

print("Loading data")

df = pd.read_csv(
    fr"C:\Users\Jacob\Downloads\final_2_training_data.csv"
)

df = df[(df["gesture"] != 0) & (df["gesture"] != 1)].copy()

df["participant_id"] = df["participant_id"].astype(str)

windows = []
window_labels = []
groups = []

print("Creating windows")

pbar = tqdm(
    total=number_of_combinations, desc="Training models", unit="model"
)

for (participant,recording,contraction), segment in df.groupby(["participant_id", "recording", "contraction"]):

    segment = segment.sort_values("time_s")

    signal = segment[channels].to_numpy()

    gesture = int(segment["gesture"].iloc[0])

    # Hele samme recording ender i samme fold
    group_id = f"{participant}_{recording}"

    for start in range(0, len(signal) - window_size + 1, step):

        stop = start + window_size
        window = signal[start:stop]
        windows.append(window)
        window_labels.append(gesture)
        groups.append(group_id)

windows = np.array(windows)
window_labels = np.array(window_labels)
groups = np.array(groups)

print(f"Number of windows: {len(windows)}")

cv = StratifiedGroupKFold(
    n_splits=number_of_folds,
    shuffle=True,
    random_state=42
)

GP_SUBSAMPLE = 500

results = {}
confusion_matricies = {}
all_predictions = {}

print("Begin training and validating")

for fold, (train_idx, test_idx) in enumerate(

    cv.split(windows, window_labels, groups)

):

    X_train_windows = windows[train_idx]
    X_test_windows = windows[test_idx]

    Y_train = window_labels[train_idx]
    Y_test = window_labels[test_idx]

    print(
        f"\nFold {fold + 1}"
        f" | Train windows: {len(X_train_windows)}"
        f" | Test windows: {len(X_test_windows)}"
    )

    for wamp in wamp_threshold:

        for ssc in ssc_threshold:

            train_features = []

            for window in X_train_windows:

                feat = feature_extraction(window.T,wamp,ssc)

                train_features.append(feat.flatten())

            x_train = np.array(train_features)

            test_features = []

            for window in X_test_windows:

                feat = feature_extraction(window.T,wamp,ssc)

                test_features.append(feat.flatten())

            x_test = np.array(test_features)

            for name, model in zip(names,classifiers):
 
                start_time = perf_counter_ns()

                clf = make_pipeline(
                    StandardScaler(),
                    clone(model)
                )

                if (name == "Gaussian Process"and len(Y_train) > GP_SUBSAMPLE):

                    idx = resample(np.arange(len(Y_train)),
                        n_samples=GP_SUBSAMPLE,
                        random_state=0,
                        stratify=Y_train
                    )

                    clf.fit(x_train[idx],Y_train[idx])

                else:

                    clf.fit(x_train,Y_train)
                y_pred = clf.predict(x_test)
                score = np.mean(y_pred == Y_test)
                #score = clf.score(x_test,Y_test)

                

                # end_time = perf_counter_ns()

                # key = (name, wamp, ssc)

                # if key not in all_predictions:

                #     all_predictions[key] = {"True": [],"Pred": []}

                # all_predictions[key]["True"].extend(Y_test)

                # all_predictions[key]["Pred"].extend(y_pred)

                f1 = f1_score(Y_test, y_pred, average="macro")

                results[(name, wamp, ssc, fold)] = (score, f1)

                #confusion_matricies[(name, wamp, ssc, fold)] = confusion_matrix(Y_test, y_pred)
                pbar.update(1)
                # print(
                #     f"{name:<25}"
                #     f" Fold={fold + 1}"
                #     f" WAMP={wamp}"
                #     f" SSC={ssc}"
                #     f" Acc={score:.3f}"
                #     f" F1={f1:.3f}"
                #     f" Time={(end_time - start_time)/1e6:.1f} ms"
                #     f" Combination {number_of_combinations} : {current_combination_number}"
                # )
                current_combination_number += 1
                
                
pbar.close()


        # prints the scores in order of highest to lowest
print("\nTest accuracy (trained on all 8 channels):")
for (name,wamp,ssc,fold), (score,f1) in sorted(results.items(), key=lambda kv: -kv[1][0]):
      print(f"{name:<20} | Fold: {fold} | WAMP: {wamp:<5} | SSC: {ssc:<5} | Accuracy: {score:.3f} | F1: {f1:.3f}")
print(f"Different configurations tested: {len(results)}")



records = []
for (name, wamp, ssc, fold), (score,f1) in results.items():
    records.append({"model" : name, "wamp" : wamp, "ssc" : ssc, "fold" : fold, "score" : score, "f1" : f1})
df_results = pd.DataFrame(records)

f1_heatmap_matricies = {}
f1_std_heatmap_matricies = {}
score_heatmap_matricies = {}
score_std_heatmap_matricies = {}
for name in names:
    df_heatmaps = (df_results[df_results["model"] == name].groupby(["wamp","ssc"])["f1"].mean().reset_index())
    df_heatmaps_std = (df_results[df_results["model"] == name].groupby(["wamp","ssc"])["f1"].std().reset_index())
    df_score_heatmaps =  (df_results[df_results["model"] == name].groupby(["wamp","ssc"])["score"].mean().reset_index())
    df_score_heatmaps_std = (df_results[df_results["model"] == name].groupby(["wamp","ssc"])["score"].std().reset_index())
    f1_heatmap_matricies[name] = df_heatmaps.pivot(index="wamp", columns="ssc", values="f1")
    f1_std_heatmap_matricies[name] = df_heatmaps_std.pivot(index="wamp", columns="ssc", values="f1")
    score_heatmap_matricies[name] = df_score_heatmaps.pivot(index="wamp", columns="ssc", values="score")
    score_std_heatmap_matricies[name] = df_score_heatmaps_std.pivot(index="wamp", columns="ssc", values="score")




# # Find bedste threshold-kombination for hver model
# best_results = {}
# amount_of_cm_matrices_to_compare = len(results) **2
# pbar2 = tqdm(total=amount_of_cm_matrices_to_compare, desc="Finding best model", unit="model")
# print(f"Amount of confusion matrices to compare: {amount_of_cm_matrices_to_compare}")
# best_result_counter = 1
# for (name, wamp, ssc, fold), (score,f1) in results.items():
    
#     scores = []
#     f1_scores = []
#     for (name2, wamp2, ssc2, fold2), (score2,f12) in results.items():
#         if name == name2 and wamp == wamp2 and ssc == ssc2:
#             scores.append(score2)
#             f1_scores.append(f12)
#         # now = time.localtime()
#         # print(f"Combination {amount_of_cm_matrices_to_compare}:{best_result_counter} at: {now.tm_hour}:{now.tm_min}:{now.tm_sec}")
#         # best_result_counter += 1
#         pbar2.update(1)
#     scores_mean = np.mean(scores)
#     scores_std = np.std(scores)
#     f1_mean = np.mean(f1_scores)
#     f1_std = np.std(f1_scores) 
        
#     if name not in best_results or scores_mean > best_results[name][0]:
#         best_results[name] = (scores_mean, scores_std, f1_mean, f1_std, wamp, ssc)
# pbar2.close()

# for key, value in all_predictions.items():
#     confusion_matricies[key] = confusion_matrix(value["True"], value["Pred"])


# Plot confusion matrix for hver models bedste konfiguration 


# for name, (score, score_std, f1, f1_std, wamp, ssc) in best_results.items():

#     cm = confusion_matricies[(name, wamp, ssc)]

#     disp = ConfusionMatrixDisplay(
#         confusion_matrix=cm,
#         display_labels=sorted(df["gesture"].unique())
#     )
#     title = fr"{name}_WAMP_{wamp}_SSC_{ssc}_Accuracy_{score:.3f}_F1_{f1:.3f}"
#     disp.plot(cmap="Blues", values_format="d")
#     plt.title(
#         f"{name}\n WAMP: {wamp}, SSC: {ssc}, Accuracy: {score:.3f} ± {score_std:.3f} , F1: {f1:.3f} ± {f1_std:.3f}"
#     )
#     plt.tight_layout()
#     plt.savefig(f"{title}.pdf",dpi=300,bbox_inches="tight")
# total_end_time = perf_counter_ns()
# print(fr"Total training time: {(total_end_time - total_start_time) / 1e9} s")
# plt.show()  
import seaborn as sns
import matplotlib.pyplot as plt

for name in names:

    fig, ax = plt.subplots(1, 2, figsize=(16, 6))

    sns.heatmap(
        f1_heatmap_matricies[name],
        annot=False,
        fmt=".3f",
        cmap="viridis",
        ax=ax[0]
    )

    ax[0].set_title("Mean F1")
    ax[0].set_xlabel("SSC")
    ax[0].set_ylabel("WAMP")

    sns.heatmap(
        f1_std_heatmap_matricies[name],
        annot=False,
        fmt=".3f",
        cmap="magma",
        ax=ax[1],
        vmin=f1_std_heatmap_matricies[name].min().min(),
        vmax=f1_std_heatmap_matricies[name].max().max()
    )

    ax[1].set_title("F1 Std")
    ax[1].set_xlabel("SSC")
    ax[1].set_ylabel("WAMP")

    fig.suptitle(name)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    title = fr"f1_{name}_{timestamp}"
    plt.tight_layout()
    plt.savefig(fr"Files\Heatmaps\{title}.pdf",dpi=300,bbox_inches="tight")
    
    fig, ax = plt.subplots(1, 2, figsize=(16, 6))

    sns.heatmap(
        score_heatmap_matricies[name],
        annot=False,
        fmt=".3f",
        cmap="viridis",
        ax=ax[0]
    )

    ax[0].set_title("Mean Accuracy")
    ax[0].set_xlabel("SSC")
    ax[0].set_ylabel("WAMP")

    sns.heatmap(
        score_std_heatmap_matricies[name],
        annot=False,
        fmt=".3f",
        cmap="magma",
        ax=ax[1],
        vmin=score_std_heatmap_matricies[name].min().min(),
        vmax=score_std_heatmap_matricies[name].max().max()
    )

    ax[1].set_title("Accuracy Std")
    ax[1].set_xlabel("SSC")
    ax[1].set_ylabel("WAMP")

    fig.suptitle(name)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    title = fr"Accuracy_{name}_{timestamp}"
    plt.tight_layout()
    plt.savefig(fr"Files\Heatmaps\{title}.pdf",dpi=300,bbox_inches="tight")
plt.show()