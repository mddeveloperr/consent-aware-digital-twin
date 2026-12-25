# Consent-Aware Emotional Digital Twin

Research prototype for the paper *Secure and Consent-Aware Emotional Digital Twins: An AI-Blockchain Framework for Ethical Data Sharing* (Dilawar Ali, Ulster University).

The system estimates a user's emotional state from a face image, keeps it in a digital twin, and uses it to grant or revoke data-sharing consent. Decisions can be logged to the Ethereum Sepolia test network.

> **Research prototype.** The API has no authentication. Run it locally, and do not use it with real patient or user data.

## How it works

1. **Emotion model** (`AI_Emotion_Detection/`): looks at the user's face and recognises one of six emotions: anger, fear, happiness, neutral, sadness or surprise. This tells the system how the user appears to feel when consent is requested.
2. **Digital twin** (`server/services/`): keeps an up-to-date digital profile of the user, with their current emotion, emotional history and consent status. This lets each decision consider recent behaviour as well as a single moment.
3. **Consent analyzer** (`server/services/`): decides whether data sharing should be allowed. It grants consent when the user appears calm or positive and their recent emotions are stable, and revokes it when they appear distressed or their emotion cannot be read.
4. **Blockchain log** (`server/services/`): keeps a tamper-evident record of each logged consent decision, so it can be checked later. The user's identity is not shown in the record.
5. **Dashboard** (`src/`): shows the user their detected emotion, their digital twin and their consent history, and lets them respond to consent requests.

## Setup

Requires Python 3.11 to 3.13, Node.js 20+ and MongoDB (Docker optional).

```bash
cp .env.template .env            # then edit .env
docker compose up -d             # local MongoDB; skip if you have your own

python -m venv venv
source venv/bin/activate         # Windows: venv\Scripts\activate
pip install -r server/requirements.txt
cd server && python app.py       # API on http://localhost:5002
```

In a second terminal:

```bash
npm ci
npm run dev                      # dashboard on http://localhost:8080
```

Blockchain logging needs an Ethereum Sepolia wallet, set in `.env`. Without one, records are simulated and labelled as such.

Run the tests with `python -m pytest tests`.

## Emotion model

### Results

Results of the paper's 6-class model on the test set of 10,817 images. Training records are in [`AI_Emotion_Detection/paper_run/`](AI_Emotion_Detection/paper_run/).

| Metric | Value |
|---|---|
| Test accuracy | **88.07%** |
| Test loss | 0.5703 |
| Best validation accuracy | 86.55% |
| Final validation accuracy | 86.03% |
| Final training accuracy | 92.75% |

| Emotion | Test images | Correct | Precision | Recall | F1 score |
|---|---|---|---|---|---|
| Anger | 1,700 | 1,525 | 0.9154 | 0.8971 | 0.9061 |
| Fear | 1,827 | 1,552 | 0.9994 | 0.8495 | 0.9183 |
| Happiness | 1,827 | 1,710 | 0.8930 | 0.9360 | 0.9140 |
| Neutral | 1,827 | 1,589 | 0.7502 | 0.8697 | 0.8056 |
| Sadness | 1,809 | 1,465 | 0.8679 | 0.8098 | 0.8379 |
| Surprise | 1,827 | 1,686 | 0.8982 | 0.9228 | 0.9104 |

![Confusion matrix](AI_Emotion_Detection/paper_run/confusion_matrix.png)

### Training configuration

| Setting | Value |
|---|---|
| Input | 48x48 grayscale |
| Training / validation / test images | 35,605 / 8,897 / 10,817 |
| Parameters | 7,187,654 |
| Optimizer | Adam, learning rate 0.001 |
| Loss | Categorical cross-entropy |
| Batch size | 64 |
| Epochs | 100 |

### Demo model

`models/emotion_model.h5`, used by the server, is an earlier 8-class FERPlus model, not the model in the results above.

### Train and evaluate

The dataset is not included. Get FER2013 from [Kaggle](https://www.kaggle.com/c/challenges-in-representation-learning-facial-expression-recognition-challenge) and the labels from [FERPlus](https://github.com/microsoft/FERPlus), then arrange the images as `train/<emotion>/` and `test/<emotion>/`, in a folder or a zip. GAN images must be named `generated_*`.

```bash
cd AI_Emotion_Detection
python evaluate_model.py models/emotion_model.h5 DATASET            # add --ferplus for 8 classes
python train_emotion_model.py DATASET                               # with GAN images
python train_emotion_model.py DATASET --no-gan                      # baseline without them
```

Training needs a GPU. [`train_on_colab.ipynb`](AI_Emotion_Detection/train_on_colab.ipynb) runs both versions on Google Colab. To use a new model in the server, set `EMOTION_MODEL_PATH`.

## GAN experiments

`GANs/` contains the class-balancing experiments: a per-class DCGAN (`train_dcgan_balancing.py`, the method in the paper), a conditional WGAN-GP and a StyleGAN2-ADA projection (both Colab notebooks). By default the DCGAN script adds synthetic images to the training set only. Set `SYNTHETIC_TEST_IMAGES = True` to rebuild the paper's test set.

## Main API endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Service status |
| POST | `/api/emotion/analyze` | Classify a face image |
| POST | `/api/twins` | Create a digital twin |
| GET | `/api/twins/<user_id>/dashboard` | Dashboard data |
| POST | `/api/consent/analyze` | Make a consent decision |
| POST | `/api/consent/request` | Request consent |
| POST | `/api/consent/grant` | Answer a consent request |
| POST | `/api/consent/revoke` | Revoke consent |
| POST | `/api/blockchain/log` | Log a grant or revoke decision |
| POST | `/api/credentials/verify` | Verify a consent credential |

## Limitations

- Facial expression is an unreliable proxy for how someone feels or whether they can consent.
- Consent decisions follow fixed rules and have not been validated against independent human judgement.
- Consent requests handled by `/api/consent/request`, `/grant` and `/revoke` are held in memory and lost on restart.

## Licence and citation

MIT, see [LICENSE](LICENSE). To cite this work, see [CITATION.cff](CITATION.cff).
