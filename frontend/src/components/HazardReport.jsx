import { api, isDemo } from '../services/api.js';
import { useRequest } from '../services/useRequest.js';
import { hazardCategories } from '../data/hazardCategories.js';

export default function HazardReport({ location }) {
  const report = useRequest();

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
    <form className="report-form" onSubmit={submit}>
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
      {report.data?.status === 'pending' && (
  <p role="status">
    {isDemo
      ? 'Демо: отправка успешна. Сообщение не отправлено на сервер.'
      : 'Сообщение принято и ожидает модерации.'}
  </p>
)}
    </form>
  );
}
