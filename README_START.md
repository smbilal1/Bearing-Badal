# Start the servers

One terminal per server (PowerShell).

## 1. Backend API — http://localhost:8000/docs

```powershell
cd D:\Bearing-Badal\backend
.venv\Scripts\activate
uvicorn app.main:create_app --factory --reload --port 8000
```

## 2. Email worker (sends sign-up codes and quote emails)

```powershell
cd D:\Bearing-Badal\backend
.venv\Scripts\activate
python -m app.workers.outbox_worker
```

## 3. Admin portal — http://localhost:3000

```powershell
cd D:\Bearing-Badal\Bearing-Badal-Admin
npm run dev
```

Faster (production mode): `npm run build` then `npm start`.

## 4. Customer app in the browser — http://localhost:8081

```powershell
cd D:\Bearing-Badal\Bearing-Badal-App
npx expo start --web
```

---

Stop a server: `Ctrl + C`. Start the backend (1) before the admin portal (3) and the app (4).
