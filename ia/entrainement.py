# ---------------------------------------------------
# IMPORTATION DES LIBRAIRIES
# ---------------------------------------------------

import pandas as pd
import torch

from torch import nn, optim
from torch.utils.data import Dataset, DataLoader

from sklearn.metrics import accuracy_score
from sklearn.metrics import confusion_matrix
from sklearn.metrics import ConfusionMatrixDisplay

from matplotlib import pyplot as plt
from pathlib import Path
from modele import NeuralNetwork

BASE = Path(__file__).parent

# ---------------------------------------------------
# HYPERPARAMETRES
# ---------------------------------------------------

batch_size = 32
learning_rate = 0.001
num_epochs = 100

torch.manual_seed(42)

print("Batch size :", batch_size)
print("Learning rate :", learning_rate)
print("Nombre d'epochs :", num_epochs)

# ---------------------------------------------------
# PRETRAITEMENT DES DONNEES
# ---------------------------------------------------

df = pd.read_csv(BASE / "visages.csv")

df = df.dropna()

inputs = [f"pixel_{i}" for i in range(1024)]
output = "autorise"

# Normalisation des pixels entre 0 et 1
df[inputs] = df[inputs] / 255.0

# ---------------------------------------------------
# SEPARATION DES DONNEES
# ---------------------------------------------------

df_train = df[df["ensemble"] == "train"]
df_val = df[df["ensemble"] == "validation"]
df_test = df[df["ensemble"] == "test"]

X_train = df_train[inputs].to_numpy()
y_train = df_train[output].to_numpy()

X_val = df_val[inputs].to_numpy()
y_val = df_val[output].to_numpy()

X_test = df_test[inputs].to_numpy()
y_test = df_test[output].to_numpy()

print("Entrainement :", len(y_train))
print("Validation :", len(y_val))
print("Test :", len(y_test))

# ---------------------------------------------------
# CREATION DES DATASETS
# ---------------------------------------------------

class FaceDataset(Dataset):

    def __init__(self, X, y):

        self.X = torch.tensor(
            X, dtype=torch.float32
        )

        self.y = torch.tensor(
            y, dtype=torch.float32
        ).unsqueeze(1)

    def __len__(self):
        return len(self.X)

    def __getitem__(self, idx):
        return self.X[idx], self.y[idx]


training_data = FaceDataset(X_train, y_train)
validation_data = FaceDataset(X_val, y_val)
test_data = FaceDataset(X_test, y_test)

train_dataloader = DataLoader(
    training_data,
    batch_size=batch_size,
    shuffle=True
)

val_dataloader = DataLoader(
    validation_data,
    batch_size=batch_size
)

# ---------------------------------------------------
# CREATION DU MODELE
# ---------------------------------------------------

model = NeuralNetwork()

print(model)

optimizer = optim.Adam(
    model.parameters(),
    lr=learning_rate
)

loss_fn = nn.BCEWithLogitsLoss()

# ---------------------------------------------------
# FONCTION D'ENTRAINEMENT
# ---------------------------------------------------

def train(dataloader, model, loss_fn, optimizer):

    model.train()

    total_loss = 0

    for X, y in dataloader:

        pred = model(X)

        loss = loss_fn(pred, y)

        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

        total_loss += loss.item() * len(X)

    return total_loss / len(dataloader.dataset)

# ---------------------------------------------------
# FONCTION DE VALIDATION
# ---------------------------------------------------

def validation(dataloader, model, loss_fn):

    model.eval()

    total_loss = 0

    with torch.no_grad():

        for X, y in dataloader:

            pred = model(X)

            loss = loss_fn(pred, y)

            total_loss += loss.item() * len(X)

    return total_loss / len(dataloader.dataset)

# ---------------------------------------------------
# ENTRAINEMENT DU MODELE
# ---------------------------------------------------

train_history = []
val_history = []

best_loss = float("inf")

for epoch in range(num_epochs):

    train_loss = train(
        train_dataloader,
        model,
        loss_fn,
        optimizer
    )

    val_loss = validation(
        val_dataloader,
        model,
        loss_fn
    )

    train_history.append(train_loss)
    val_history.append(val_loss)

    print(
        f"Epoch {epoch + 1}/{num_epochs} | "
        f"Train : {train_loss:.4f} | "
        f"Validation : {val_loss:.4f}"
    )

    # Sauvegarde du meilleur modele
    if val_loss < best_loss:

        best_loss = val_loss

        torch.save(
            model.state_dict(),
            BASE / "face_id.pth"
        )

print("Entrainement termine !")

# ---------------------------------------------------
# CHARGEMENT DU MEILLEUR MODELE
# ---------------------------------------------------

model.load_state_dict(
    torch.load(
        BASE / "face_id.pth",
        map_location="cpu",
        weights_only=True
    )
)

model.eval()

# ---------------------------------------------------
# EVALUATION DU MODELE
# ---------------------------------------------------

seuil = 0.90

with torch.no_grad():

    predictions = model(test_data.X)

    scores = torch.sigmoid(predictions)

    classes = (scores >= seuil).int()

    reel = test_data.y.int()

accuracy = accuracy_score(
    reel.numpy().ravel(),
    classes.numpy().ravel()
)

print("\nAccuracy :", accuracy * 100, "%")

matrice = confusion_matrix(
    reel.numpy().ravel(),
    classes.numpy().ravel(),
    labels=[0, 1]
)

print("\nMatrice de confusion :")
print(matrice)

# ---------------------------------------------------
# GRAPHIQUE DE L'ERREUR
# ---------------------------------------------------

plt.figure()

plt.plot(train_history, label="Entrainement")
plt.plot(val_history, label="Validation")

plt.title("Evolution de la perte")
plt.xlabel("Epoch")
plt.ylabel("Loss")
plt.legend()

plt.savefig(BASE / "loss.png")
plt.close()

# ---------------------------------------------------
# MATRICE DE CONFUSION
# ---------------------------------------------------

ConfusionMatrixDisplay(
    confusion_matrix=matrice,
    display_labels=["Refuse", "Autorise"]
).plot()

plt.savefig(BASE / "confusion.png")
plt.close()

print("\nModele sauvegarde : face_id.pth")
print("Graphiques sauvegardes !")
print("Fin du programme")