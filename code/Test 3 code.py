
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.metrics import confusion_matrix, ConfusionMatrixDisplay, accuracy_score, f1_score


def synchronize_data(pd1, pd2, tolerance=0.025):
    # Sortér efter timestamp, men behold alle rækker og dubletter
    pd1 = pd1.sort_values("timestamp").reset_index(drop=True)
    pd2 = pd2.sort_values("timestamp").reset_index(drop=True)

    t1 = pd1["timestamp"].to_numpy()
    t2 = pd2["timestamp"].to_numpy()

    i = 0
    j = 0

    idx1 = []
    idx2 = []

    # Match rækker i tidsmæssig rækkefølge
    while i < len(t1) and j < len(t2):
        diff = t1[i] - t2[j]

        if abs(diff) <= tolerance:
            idx1.append(i)
            idx2.append(j)
            i += 1
            j += 1

        elif diff < 0:
            i += 1

        else:
            j += 1

    # Returnér de matchede rækker
    return (
        pd1.iloc[idx1].reset_index(drop=True),
        pd2.iloc[idx2].reset_index(drop=True)
    )


def process_data(pd1, pd2):
    # 1. Synkronisér kun én gang
    pd1, pd2 = synchronize_data(pd1, pd2)

    print("\nEfter synkronisering:")
    print("PD1:", len(pd1))
    print("PD2:", len(pd2))
    print("Ground truth værdier:")
    print(pd1["value"].value_counts().sort_index())

    # 2. Find starten på hver ny værdi, der ikke er 0
    values = pd1["value"]

    starts = values.ne(values.shift()) & values.ne(0)
    start_timestamps = pd1.loc[starts, "timestamp"].to_numpy()

    print("Antal perioder med ikke-nul-værdier:", len(start_timestamps))

    # 3. Lav én fælles maske til begge datasæt
    remove_mask = np.zeros(len(pd1), dtype=bool)

    for start in start_timestamps:
        remove_mask |= (
            (pd1["timestamp"] >= start) &
            (pd1["timestamp"] < start + 1)
        ).to_numpy()

    # Brug samme maske på begge datasæt
    pd1 = pd1.loc[~remove_mask].reset_index(drop=True)
    pd2 = pd2.loc[~remove_mask].reset_index(drop=True)

    print("\nEfter fjernelse af første sekund:")
    print("PD1:", len(pd1))
    print("PD2:", len(pd2))
    print(pd1["value"].value_counts().sort_index())

    # 4. Fjern alle rækker, hvor ground truth er 0
    valid_mask = pd1["value"].ne(0)

    pd1 = pd1.loc[valid_mask].reset_index(drop=True)
    pd2 = pd2.loc[valid_mask].reset_index(drop=True)

    print("\nEndelige ground truth værdier:")
    print(pd1["value"].value_counts().sort_index())
    print("PD1:", len(pd1))
    print("PD2:", len(pd2))

    return pd1, pd2



def main():

    people = [1, 2, 3, 4, 5]
    combined_ground_truth = []
    combined_predicted = []

    valid_timestamps = {
        1: [1796984630, 1796984930],
        2: [1796985300, 1796985600],
        3: [1796986000, 1796986300],
        4: [1796986600, 1796986900],
        5: [1796988700, 1796989000]
    }

    for person in people:

        timestamps = valid_timestamps[person]

        pd1 = pd.read_csv(
            fr"Files\Test3 data\Test3_ground_truth_ps{person}.csv"
        )

        pd2 = pd.read_csv(
            fr"Files\Test3 data\Test3_valid_ps{person}.csv"
        )

        print(f"\n========== PERSON {person} ==========")

        # 1. Filtrer gyldige tidsintervaller
        pd1 = pd1[
            (pd1["timestamp"] >= timestamps[0]) &
            (pd1["timestamp"] <= timestamps[1])
        ].reset_index(drop=True)

        pd2 = pd2[
            (pd2["timestamp"] >= timestamps[0]) &
            (pd2["timestamp"] <= timestamps[1])
        ].reset_index(drop=True)

        print("\nEfter tidsfiltrering:")
        print("PD1:", len(pd1))
        print("PD2:", len(pd2))

        # 2. Behandl og synkronisér datasættene
        pd1, pd2 = process_data(pd1, pd2)
        combined_ground_truth.append(pd1["value"])
        combined_predicted.append(pd2["value"])

        # Her kan du eventuelt gemme de færdige datasæt
        # pd1.to_csv(...)
        # pd2.to_csv(...)
        cm = confusion_matrix(pd1["value"],pd2["value"], labels=[2, 3, 4], normalize='true')
        cm = cm * 100
        disp = ConfusionMatrixDisplay(confusion_matrix=cm, display_labels=["Flexion", "Extension", "Rest/other"])
        acc = accuracy_score(pd1["value"],pd2["value"])
        f1 = f1_score(pd1["value"], pd2["value"], average="macro")
        disp.plot(cmap="Blues")
        for text in disp.text_.ravel():
            text.set_text(text.get_text() + "%")
        for i in range(cm.shape[0]):
            for j in range(cm.shape[1]):
                disp.text_[i, j].set_text(f"{cm[i, j]:.1f}%")
        title = fr"Participant {person}, Accuracy: {acc:.3f}, F1-score: {f1:.3f}"
        plt.title(title)
        plt.tight_layout()
        plt.savefig(fr"Files\Test3 data\Test3 plots\Participant_{person}.pdf", dpi=300, bbox_inches="tight")


    all_ground_truth = pd.concat(combined_ground_truth, ignore_index=True)
    all_predicted = pd.concat(combined_predicted, ignore_index=True)

    cm = confusion_matrix(all_ground_truth, all_predicted, labels=[2, 3, 4], normalize='true')
    cm = cm * 100
    disp = ConfusionMatrixDisplay(confusion_matrix=cm, display_labels=["Flexion", "Extension", "Rest/other"])
    acc = accuracy_score(all_ground_truth, all_predicted)
    f1 = f1_score(all_ground_truth, all_predicted, average="macro")
    disp.plot(cmap="Blues")
    for text in disp.text_.ravel():
        text.set_text(text.get_text() + "%")
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            disp.text_[i, j].set_text(f"{cm[i, j]:.1f}%")
    title = fr"Combined, Accuracy: {acc:.3f}, F1-score: {f1:.3f}"
    plt.title(title)
    plt.tight_layout()
    plt.savefig(fr"Files\Test3 data\Test3 plots\combined.pdf", dpi=300, bbox_inches="tight")
    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    main()
