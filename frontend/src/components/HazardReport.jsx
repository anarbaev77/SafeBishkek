import { useEffect, useRef } from 'react';
import { api, isDemo } from '../services/api.js';
import { useRequest } from '../services/useRequest.js';
import { hazardCategories } from '../data/hazardCategories.js';

export default function HazardReport({ location, onClose, onChangeLocation }) {
  const report = useRequest();
  const dialog = useRef(null);
  const isSubmitted = report.data?.status === 'pending';

  useEffect(() => {
    const element = dialog.current;
    element.showModal();
    return () => element.close();
  }, []);

  function submit(event) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const description = fields.get('description').trim();
    if (description.length < 3) {
      event.currentTarget.elements.description.reportValidity();
      return;
    }
    report.run(signal => api.reportHazard({
      category: fields.get('category'), severity: Number(fields.get('severity')),
      description, location
    }, signal));
  }

  return (
    <dialog ref={dialog} className="report-dialog" aria-labelledby="report-title" onCancel={event => {
      event.preventDefault();
      onClose();
    }}>
      <header className="dialog-header">
        <h2 id="report-title">
  {isSubmitted
    ? (isDemo ? 'Демо: отправка имитирована' : 'Сообщение отправлено')
    : 'Сообщить об опасности'}
</h2>
        <button type="button" className="button-secondary close-dialog" aria-label="Закрыть" onClick={onClose}>×</button>
      </header>
      {isSubmitted ? <div className="report-success">
        <span className="success-mark" aria-hidden="true">✓</span>
      <p role="status">
  {isDemo
    ? 'Демо: отправка выполнена только в браузере. Сообщение не отправлено на сервер и не сохранено.'
    : 'Сообщение принято и ожидает модерации.'}
</p>
<p>
  {isDemo
    ? 'Это демонстрационная запись. Она не появится на публичной карте.'
    : 'После проверки опасность может появиться на карте.'}
</p>
        <button type="button" onClick={onClose}>Вернуться к карте</button>
      </div> : <form className="report-form" onSubmit={submit}>
        <div className="report-location">
          <span>Место выбрано на карте</span>
          <button className="button-text" type="button" onClick={onChangeLocation}>Изменить</button>
        </div>
        <label>Категория
          <select name="category">
            {Object.entries(hazardCategories).map(([id, category]) => (
              <option key={id} value={id}>{category.label}</option>
            ))}
          </select>
        </label>
        <label>Серьёзность
          <select name="severity" defaultValue="3">
            {[1, 2, 3, 4, 5].map(level => <option key={level}>{level}</option>)}
          </select>
        </label>
        <label>Описание
          <textarea name="description" required minLength={3} maxLength={500}
            onChange={event => event.currentTarget.setCustomValidity(
              event.currentTarget.value.trim().length < 3 ? 'Введите от 3 до 500 символов.' : ''
            )} />
        </label>
        <button disabled={report.status === 'loading' || report.status === 'success'}>
          {report.status === 'loading' ? 'Отправляем…' : 'Отправить на модерацию'}
        </button>
        {report.error && <p role="alert">{report.error.message}</p>}
      </form>}
    </dialog>
  );
}
