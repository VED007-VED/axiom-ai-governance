import { Link } from 'react-router-dom';

function NotFoundPage() {
  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Page Not Found</h1>
      </div>
      <div className="card">
        <p style={{ marginTop: 0 }}>The requested view does not exist in Axiom.</p>
        <Link to="/" className="btn">
          Return to Overview
        </Link>
      </div>
    </div>
  );
}

export default NotFoundPage;
