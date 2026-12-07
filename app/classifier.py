"""Compare keyword rules and a trained TF-IDF / Naive Bayes classifier."""
import csv
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline
from sklearn.metrics import accuracy_score, f1_score
from app.models import CATEGORIES, clean_text

KEYWORDS = {'ui': ('кнопк','интерфейс','шрифт','иконк','верстк','меню'),
            'auth': ('парол','авторизац','логин','сесси','токен','аккаунт'),
            'performance': ('медлен','завис','задерж','процессор','памят','долго'),
            'data': ('баз','сохран','дублик','импорт','запис','данны'),
            'functional': ('расчет','рассчит','скидк','вычисл','формул','услови')}
LABELS = tuple(KEYWORDS)

def keyword_predict(text):
    text = clean_text(text, 'Описание').casefold()
    scores = {k: sum(word in text for word in words) for k,words in KEYWORDS.items()}
    best = max(scores.values())
    winners = [k for k,v in scores.items() if v == best]
    return winners[0] if best and len(winners) == 1 else ''

def load_examples(path):
    try:
        with Path(path).open(encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f, delimiter=';', strict=True)
            if not reader.fieldnames or len(reader.fieldnames) != 2 or set(reader.fieldnames) != {'text', 'category'}:
                raise ValueError('Некорректные заголовки CSV классификации')
            rows = list(reader)
    except (csv.Error, UnicodeError) as exc:
        raise ValueError('Некорректный CSV классификации') from exc
    if not rows or any(set(r) != {'text','category'} or not isinstance(r['category'],str) or r['category'] not in LABELS for r in rows):
        raise ValueError('Некорректные данные классификации')
    texts = [clean_text(r['text'], 'Описание') for r in rows]
    labels = [r['category'] for r in rows]
    if set(labels) != set(LABELS) or len({t.casefold() for t in texts}) != len(texts):
        raise ValueError('В выборке нужны все категории и уникальные тексты')
    return texts, labels

class Classifier:
    def __init__(self, data_dir):
        data_dir = Path(data_dir)
        train_x, train_y = load_examples(data_dir / 'train.csv')
        self.test_x, self.test_y = load_examples(data_dir / 'test.csv')
        if {t.casefold() for t in train_x} & {t.casefold() for t in self.test_x}:
            raise ValueError('Обучающая и проверочная выборки пересекаются')
        self.train_size = len(train_x)
        self.model = make_pipeline(TfidfVectorizer(analyzer='char_wb', ngram_range=(3,5)), MultinomialNB())
        self.model.fit(train_x, train_y)

    def predict(self, text):
        text = clean_text(text, 'Описание')
        return {'rule':keyword_predict(text), 'model':str(self.model.predict([text])[0])}

    def evaluate(self):
        results = {'rule':[keyword_predict(t) for t in self.test_x], 'model':self.model.predict(self.test_x)}
        return {k:{'accuracy':float(accuracy_score(self.test_y, v)), 'f1':float(f1_score(self.test_y, v, labels=LABELS, average='macro', zero_division=0))} for k,v in results.items()}
