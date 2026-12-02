
import app from './app.js';
import { pool } from './db/pool.js';

const PORT = process.env.PORT || 3001;

// Fail fast: a production server with missing settings should refuse to start
if (process.env.NODE_ENV === 'production') {
    const missing = ['DATABASE_URL', 'JWT_SECRET'].filter(
        (name) => !process.env[name]
    );

    if (missing.length > 0) {
        console.error(`Missing environment variables: ${missing.join(', ')}`);
        process.exit(1);
    }
}

const server = app.listen(PORT, () => {
    console.log(`API running on port ${PORT}`);
});

// Platforms stop a container by sending SIGTERM.
// Finish current requests, close the database, and exit.
process.on('SIGTERM', () => {
    console.log('SIGTERM received, shutting down');

    server.close(async () => {
        try {
            await pool.end();
            process.exit(0);
        } catch (error) {
            console.error('Error closing database pool:', error);
            process.exit(1);
        }
    });
});
