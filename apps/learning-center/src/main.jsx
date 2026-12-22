import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App.jsx';
import './index.css';

// 把全站包在 ErrorBoundary 內，避免任何元件 throw 造成白畫面。
// 本檔自定義 RootErrorBoundary（下方 class），包住 <App />。
const Fallback = () => (
  <div className="min-h-screen bg-red-50 text-red-900 p-6">
    <div className="max-w-3xl mx-auto bg-white border border-red-200 rounded-xl shadow-sm p-6">
      <h2 className="text-lg font-bold mb-2">發生未預期的錯誤</h2>
      {/* 只顯示通用文案；error.message / stack 僅進 console（componentDidCatch），不呈現給使用者 */}
      <p className="text-sm text-red-700">發生未預期的錯誤，請稍後再試</p>
    </div>
  </div>
);

class RootErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }
  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }
  componentDidCatch(error, info) {
    console.error('[RootErrorBoundary]', error, info.componentStack);
  }
  render() {
    if (this.state.hasError) {
      return <Fallback />;
    }
    return this.props.children;
  }
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <RootErrorBoundary>
      <App />
    </RootErrorBoundary>
  </React.StrictMode>
);
