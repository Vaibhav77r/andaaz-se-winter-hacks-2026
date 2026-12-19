import '@testing-library/jest-dom';

class ResizeObserverMock {
  observe() {}
  unobserve() {}
  disconnect() {}
}

globalThis.ResizeObserver = ResizeObserverMock;

if (!URL.createObjectURL) {
  URL.createObjectURL = () => 'blob:mock-preview-url';
}
if (!URL.revokeObjectURL) {
  URL.revokeObjectURL = () => {};
}
