import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { Toaster } from 'react-hot-toast';
import App from '../App';
import { extractErrorMessage, normalizeTrendsData } from '../utils/formatters';
import api, {
  authAPI,
  dashboardAPI,
  inspectionAPI,
  reportAPI,
  TOKEN_KEY,
  USER_KEY,
} from '../services/api';

vi.mock('../services/api', async () => {
  const actual = await vi.importActual('../services/api');
  return {
    ...actual,
    authAPI: {
      login: vi.fn(),
      register: vi.fn(),
      getMe: vi.fn(),
    },
    dashboardAPI: {
      getSummary: vi.fn(),
      getDefectDistribution: vi.fn(),
      getTrends: vi.fn(),
      getRecent: vi.fn(),
    },
    inspectionAPI: {
      ...actual.inspectionAPI,
      list: vi.fn(),
      delete: vi.fn(),
    },
    reportAPI: {
      getReport: vi.fn(),
    },
  };
});

function renderAtRoute(initialEntry = '/') {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <App />
      <Toaster />
    </MemoryRouter>
  );
}

describe('VisionGuard App', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.clearAllMocks();
  });

  it('redirects unauthenticated users to the Login page', async () => {
    renderAtRoute('/');

    expect(
      await screen.findByRole('heading', { name: /visionguard/i })
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: /sign in/i })
    ).toBeInTheDocument();
  });

  it('renders the Register page at /register', async () => {
    renderAtRoute('/register');

    expect(
      await screen.findByRole('heading', { name: /create operator account/i })
    ).toBeInTheDocument();
    expect(screen.getByLabelText(/full name/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/confirm password/i)).toBeInTheDocument();
  });

  it('renders the 404 page on unknown routes', async () => {
    renderAtRoute('/some-unknown-route');

    expect(await screen.findByText('404')).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { name: /page not found/i })
    ).toBeInTheDocument();
  });

  it('renders the Dashboard when authenticated', async () => {
    localStorage.setItem(TOKEN_KEY, 'mock-jwt-token');
    localStorage.setItem(
      USER_KEY,
      JSON.stringify({ id: 1, name: 'Alex Chen', email: 'alex@visionguard.ai' })
    );

    authAPI.getMe.mockResolvedValue({
      id: 1,
      name: 'Alex Chen',
      email: 'alex@visionguard.ai',
    });
    dashboardAPI.getSummary.mockResolvedValue({
      total_inspections: 128,
      defective_count: 14,
      clean_count: 114,
      total_defects: 27,
    });
    dashboardAPI.getDefectDistribution.mockResolvedValue([
      { category: 'Scratch', count: 12 },
      { category: 'Dent', count: 9 },
    ]);
    dashboardAPI.getTrends.mockResolvedValue([
      { date: '2026-11-20', total: 20, defective: 3, clean: 17 },
    ]);
    dashboardAPI.getRecent.mockResolvedValue([]);

    renderAtRoute('/');

    await waitFor(() => {
      expect(
        screen.getByText(/production quality overview/i)
      ).toBeInTheDocument();
    });

    expect(await screen.findByText('128')).toBeInTheDocument();
    expect(screen.getByText('14')).toBeInTheDocument();
    expect(screen.getByText('114')).toBeInTheDocument();
    expect(screen.getByText('27')).toBeInTheDocument();
  });

  it('attaches Bearer token in Axios request interceptor and ignores malformed tokens', () => {
    const requestHandler = api.interceptors.request.handlers[0].fulfilled;

    localStorage.setItem(TOKEN_KEY, 'valid.jwt.token');
    const validConfig = requestHandler({ headers: {} });
    expect(validConfig.headers.Authorization).toBe('Bearer valid.jwt.token');

    for (const bad of ['', '   ', 'undefined', 'null']) {
      localStorage.setItem(TOKEN_KEY, bad);
      const badConfig = requestHandler({ headers: {} });
      expect(badConfig.headers.Authorization).toBeUndefined();
    }
  });

  it('renders /inspections without redirecting to /login when authenticated', async () => {
    localStorage.setItem(TOKEN_KEY, 'mock-jwt-token');
    localStorage.setItem(
      USER_KEY,
      JSON.stringify({ id: 1, name: 'Alex Chen', email: 'alex@visionguard.ai' })
    );

    authAPI.getMe.mockResolvedValue({
      id: 1,
      name: 'Alex Chen',
      email: 'alex@visionguard.ai',
    });
    inspectionAPI.list.mockResolvedValue({
      inspections: [],
      total: 0,
      page: 1,
      per_page: 10,
    });

    renderAtRoute('/inspections');

    expect(
      await screen.findByRole('heading', { name: /inspection history/i, level: 2 })
    ).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /sign in/i })).not.toBeInTheDocument();
  });

  it('rejects passwords shorter than 8 characters on RegisterPage before calling API', async () => {
    renderAtRoute('/register');

    fireEvent.change(await screen.findByLabelText(/full name/i), {
      target: { value: 'Test Operator' },
    });
    fireEvent.change(screen.getByLabelText(/email address/i), {
      target: { value: 'operator@visionguard.ai' },
    });
    fireEvent.change(screen.getByLabelText(/^password$/i), {
      target: { value: 'pass12' },
    });
    fireEvent.change(screen.getByLabelText(/confirm password/i), {
      target: { value: 'pass12' },
    });
    fireEvent.click(screen.getByRole('button', { name: /create account/i }));

    expect(
      await screen.findByText(/password must be at least 8 characters long/i)
    ).toBeInTheDocument();
    expect(authAPI.register).not.toHaveBeenCalled();
  });

  it('extractErrorMessage formats FastAPI 422 details instead of generic message', () => {
    const axiosErr = {
      response: {
        data: {
          detail: 'Request validation failed',
          error_code: 'REQUEST_VALIDATION_ERROR',
          details: [
            {
              type: 'string_too_short',
              loc: ['body', 'password'],
              msg: 'String should have at least 8 characters',
            },
          ],
        },
      },
    };

    expect(extractErrorMessage(axiosErr)).toBe(
      'password: String should have at least 8 characters'
    );
  });

  it('renders ReportsPage with inspection_id and downloads the matching PDF report', async () => {
    localStorage.setItem(TOKEN_KEY, 'mock-jwt-token');
    localStorage.setItem(
      USER_KEY,
      JSON.stringify({ id: 1, name: 'Alex Chen', email: 'alex@visionguard.ai' })
    );

    authAPI.getMe.mockResolvedValue({
      id: 1,
      name: 'Alex Chen',
      email: 'alex@visionguard.ai',
    });
    inspectionAPI.list.mockResolvedValue({
      inspections: [
        {
          inspection_id: 'insp-uuid-111',
          status: 'defective',
          total_defects: 5,
          created_at: '2026-11-27T12:00:00Z',
        },
        {
          inspection_id: 'insp-uuid-222',
          status: 'clean',
          total_defects: 0,
          created_at: '2026-11-27T11:00:00Z',
        },
      ],
      total: 2,
      page: 1,
      per_page: 10,
    });
    reportAPI.getReport.mockResolvedValue(new Blob(['%PDF-1.4'], { type: 'application/pdf' }));
    if (!URL.createObjectURL) {
      URL.createObjectURL = vi.fn(() => 'blob:mock-url');
    } else {
      vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:mock-url');
    }
    if (!URL.revokeObjectURL) {
      URL.revokeObjectURL = vi.fn();
    }
    window.matchMedia = vi.fn().mockImplementation((query) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});

    renderAtRoute('/reports');

    expect(await screen.findByText('Inspection #insp-uuid-111')).toBeInTheDocument();
    expect(screen.getByText('ID: insp-uuid-111')).toBeInTheDocument();
    expect(screen.getByText('Inspection #insp-uuid-222')).toBeInTheDocument();
    expect(screen.queryByText(/undefined/i)).not.toBeInTheDocument();

    const detailLinks = screen.getAllByRole('link', { name: /details/i });
    expect(detailLinks[0]).toHaveAttribute('href', '/inspections/insp-uuid-111');
    expect(detailLinks[1]).toHaveAttribute('href', '/inspections/insp-uuid-222');

    const downloadButtons = screen.getAllByRole('button', { name: /download pdf/i });
    fireEvent.click(downloadButtons[0]);
    await waitFor(() => {
      expect(reportAPI.getReport).toHaveBeenCalledWith('insp-uuid-111');
    });

    fireEvent.click(downloadButtons[1]);
    await waitFor(() => {
      expect(reportAPI.getReport).toHaveBeenCalledWith('insp-uuid-222');
    });
  });

  it('renders HistoryPage table/grid views with inspection_id, View links, and Delete target', async () => {
    localStorage.setItem(TOKEN_KEY, 'mock-jwt-token');
    localStorage.setItem(
      USER_KEY,
      JSON.stringify({ id: 1, name: 'Alex Chen', email: 'alex@visionguard.ai' })
    );
    window.matchMedia = vi.fn().mockImplementation((query) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));

    authAPI.getMe.mockResolvedValue({
      id: 1,
      name: 'Alex Chen',
      email: 'alex@visionguard.ai',
    });
    inspectionAPI.list.mockResolvedValue({
      inspections: [
        {
          inspection_id: 'hist-uuid-aaa',
          status: 'defective',
          total_defects: 5,
          created_at: '2026-11-27T12:00:00Z',
          annotated_image_url: '/storage/annotated/a.jpg',
        },
        {
          inspection_id: 'hist-uuid-bbb',
          status: 'clean',
          total_defects: 0,
          created_at: '2026-11-27T11:00:00Z',
          annotated_image_url: '/storage/annotated/b.jpg',
        },
      ],
      total: 2,
      page: 1,
      per_page: 10,
    });
    inspectionAPI.delete.mockResolvedValue({ message: 'Deleted' });

    renderAtRoute('/inspections');

    expect(await screen.findByText('Inspection #hist-uuid-aaa')).toBeInTheDocument();
    expect(screen.getByText('ID: hist-uuid-aaa')).toBeInTheDocument();
    expect(screen.getByText('Inspection #hist-uuid-bbb')).toBeInTheDocument();
    expect(screen.queryByText(/undefined/i)).not.toBeInTheDocument();

    const viewLinks = screen.getAllByRole('link', { name: /view/i });
    expect(viewLinks[0]).toHaveAttribute('href', '/inspections/hist-uuid-aaa');
    expect(viewLinks[1]).toHaveAttribute('href', '/inspections/hist-uuid-bbb');

    // Switch to grid view and verify inspection_id renders there too
    fireEvent.click(screen.getByRole('button', { name: /grid view/i }));
    expect(await screen.findByText('Inspection #hist-uuid-aaa')).toBeInTheDocument();
    expect(screen.getByText('Inspection #hist-uuid-bbb')).toBeInTheDocument();
    expect(screen.queryByText(/undefined/i)).not.toBeInTheDocument();

    // Open delete modal for first item and confirm deletion uses inspection_id
    const deleteButtons = screen.getAllByRole('button', { name: /delete inspection/i });
    fireEvent.click(deleteButtons[0]);
    const dialog = await screen.findByRole('dialog');
    fireEvent.click(within(dialog).getByRole('button', { name: /^delete inspection$/i }));

    await waitFor(() => {
      expect(inspectionAPI.delete).toHaveBeenCalledWith('hist-uuid-aaa');
    });
  });

  it('normalizes defective-only, clean-only, and mixed trends data and loads AnalyticsPage with date filter', async () => {
    expect(
      normalizeTrendsData([{ date: '2026-11-27', count: 2, total: 2, defective: 2, clean: 0 }])
    ).toEqual([{ date: '2026-11-27', total: 2, defective: 2, clean: 0 }]);

    expect(
      normalizeTrendsData([{ date: '2026-11-27', count: 2, total: 2, defective: 0, clean: 2 }])
    ).toEqual([{ date: '2026-11-27', total: 2, defective: 0, clean: 2 }]);

    expect(
      normalizeTrendsData([
        { date: '2026-11-26', count: 1, total: 1, defective: 1, clean: 0 },
        { date: '2026-11-27', count: 3, total: 3, defective: 2, clean: 1 },
      ])
    ).toEqual([
      { date: '2026-11-26', total: 1, defective: 1, clean: 0 },
      { date: '2026-11-27', total: 3, defective: 2, clean: 1 },
    ]);

    localStorage.setItem(TOKEN_KEY, 'valid-jwt-token');
    localStorage.setItem(USER_KEY, JSON.stringify({ id: 3, name: 'Harsh', email: 'abc@gmail.com' }));

    authAPI.getMe.mockResolvedValue({ id: 3, name: 'Harsh', email: 'abc@gmail.com' });
    dashboardAPI.getSummary.mockResolvedValue({
      total_inspections: 2,
      defective_count: 2,
      clean_count: 0,
      total_defects: 10,
    });
    dashboardAPI.getDefectDistribution.mockResolvedValue([
      { class_name: 'inclusion', count: 10 },
    ]);
    dashboardAPI.getTrends.mockResolvedValue([
      { date: '2026-11-27', count: 2, total: 2, defective: 2, clean: 0 },
    ]);
    inspectionAPI.list.mockResolvedValue({
      inspections: [],
      total: 0,
      page: 1,
      per_page: 100,
    });

    renderAtRoute('/analytics');

    expect(await screen.findByText('Quality Analytics')).toBeInTheDocument();
    expect(screen.getByText('Defective vs. Clean Ratio')).toBeInTheDocument();
    expect(screen.getByText('Inspection Volume Trends')).toBeInTheDocument();
    expect(dashboardAPI.getTrends).toHaveBeenCalledWith({ days: 30 });
    expect(inspectionAPI.list).toHaveBeenCalledWith({ per_page: 100 });

    fireEvent.change(screen.getByLabelText('Select timeframe'), {
      target: { value: '7' },
    });

    await waitFor(() => {
      expect(dashboardAPI.getTrends).toHaveBeenCalledWith({ days: 7 });
    });
  });
});
