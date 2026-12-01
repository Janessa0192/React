
import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { getEvents, deleteEvent } from '../api';

export default function DeleteEvent() {
  const [events, setEvents] = useState([]);
  const [selectedId, setSelectedId] = useState('');
  const [error, setError] = useState('');
  const [deleting, setDeleting] = useState(false);

  const navigate = useNavigate();

  useEffect(() => {
    async function fetchEvents() {
      try {
        const data = await getEvents();
        setEvents(data);
      } catch (err) {
        setError(err.message);
      }
    }

    fetchEvents();
  }, []);

  async function handleDelete() {
    if (!selectedId) {
      setError('Please select an event.');
      return;
    }

    try {
      setDeleting(true);
      setError('');

      await deleteEvent(selectedId);

      navigate('/');
    } catch (err) {
      setError(err.message);
      setDeleting(false);
    }
  }

  return (
    <main className='container'>
      <h1>Delete Event</h1>

      <div className='form'>
        <label>
          Select Event

          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
          >
            <option value=''>Choose an event</option>

            {events.map((event) => (
              <option key={event.id} value={event.id}>
                {event.title}
              </option>
            ))}
          </select>
        </label>

        {error && (
          <p role='alert' className='error'>
            {error}
          </p>
        )}

        <button
          onClick={handleDelete}
          disabled={deleting || !selectedId}
        >
          {deleting ? 'Deleting...' : 'Delete Event'}
        </button>
      </div>
    </main>
  );
}
