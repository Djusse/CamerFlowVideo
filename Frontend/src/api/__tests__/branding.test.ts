import api from '../axios';
import {
  uploadBrandingBackground,
  setDefaultBackground,
  deleteBrandingBackground,
} from '../branding';

jest.mock('../axios', () => ({
  __esModule: true,
  default: {
    post: jest.fn(),
    put: jest.fn(),
    delete: jest.fn(),
  },
}));

const mockedApi = api as jest.Mocked<typeof api>;

describe('Branding background API', () => {
  beforeEach(() => jest.clearAllMocks());

  it('uploads a background as multipart form data', async () => {
    mockedApi.post.mockResolvedValueOnce({ data: { backgrounds: [] } });
    const file = new File(['image'], 'fond.png', { type: 'image/png' });

    await uploadBrandingBackground(file);

    expect(mockedApi.post).toHaveBeenCalledWith(
      '/branding/upload-background',
      expect.any(FormData),
      expect.objectContaining({ headers: { 'Content-Type': 'multipart/form-data' } }),
    );
  });

  it('selects and deletes a background', async () => {
    mockedApi.put.mockResolvedValueOnce({ data: { default_backgrounds: { portrait: 'bg-1' } } });
    mockedApi.delete.mockResolvedValueOnce({ data: { backgrounds: [] } });

    await setDefaultBackground('portrait', 'bg-1');
    await deleteBrandingBackground('bg-1');

    expect(mockedApi.put).toHaveBeenCalledWith('/branding/default-background', {
      format: 'portrait',
      background_id: 'bg-1',
    });
    expect(mockedApi.delete).toHaveBeenCalledWith('/branding/background/bg-1');
  });
});
