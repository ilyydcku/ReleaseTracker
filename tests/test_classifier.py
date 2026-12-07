from pathlib import Path
import shutil
import pytest
from app.classifier import Classifier, keyword_predict, LABELS

DATA = Path(__file__).resolve().parents[1] / 'data'

def test_classifier_comparison():
    c = Classifier(DATA)
    assert c.train_size == 200 and len(c.test_x) == 50
    result = c.predict('Пароль пользователя не принимается')
    assert result['rule'] == 'auth' and result['model'] in LABELS
    assert keyword_predict('абракадабра') == ''
    scores = c.evaluate()
    assert set(scores) == {'rule','model'}
    assert all(0 <= v <= 1 for row in scores.values() for v in row.values())
    with pytest.raises(ValueError):
        c.predict(' ')

def test_reject_leakage(tmp_path):
    shutil.copy(DATA / 'train.csv', tmp_path / 'train.csv')
    shutil.copy(DATA / 'train.csv', tmp_path / 'test.csv')
    with pytest.raises(ValueError, match='пересекаются'):
        Classifier(tmp_path)
