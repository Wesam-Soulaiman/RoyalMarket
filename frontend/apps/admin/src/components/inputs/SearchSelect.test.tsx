import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createTheme, ThemeProvider } from '@mui/material/styles';
import { SearchMultiSelect, SearchSelect } from '@royalmarket/ui';
import { useState } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

afterEach(cleanup);

describe('SearchSelect', () => {
  it('filters by hidden keywords and selects the matching option', async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();

    render(
      <SearchSelect
        label="القسم"
        value=""
        options={[
          { value: '', label: 'كل الأقسام' },
          { value: 'lemon', label: 'ليمون', keywords: ['Lemon'] },
          { value: 'orange', label: 'برتقال', keywords: ['Orange'] },
        ]}
        onChange={onChange}
      />,
    );

    const input = screen.getByRole('combobox', { name: 'القسم' });
    expect(input.closest('.MuiInputBase-root')).toHaveStyle({ height: '56px' });
    await user.click(input);
    await user.clear(input);
    await user.type(input, 'Lemon');
    await user.click(await screen.findByRole('option', { name: 'ليمون' }));

    expect(onChange).toHaveBeenCalledWith('lemon');
  });

  it('keeps multiple searchable selections', async () => {
    const user = userEvent.setup();

    function Example() {
      const [value, setValue] = useState<string[]>([]);
      return (
        <SearchMultiSelect
          label="المنتجات"
          value={value}
          options={[
            { value: 'dish-soap', label: 'سائل جلي', keywords: ['Dish soap'] },
            { value: 'cleaner', label: 'منظف', keywords: ['Cleaner'] },
          ]}
          onChange={setValue}
        />
      );
    }

    render(<Example />);
    const input = screen.getByLabelText('المنتجات');
    expect(input.closest('.MuiInputBase-root')).toHaveStyle({
      height: '56px',
      flexWrap: 'nowrap',
    });
    await user.type(input, 'Dish soap');
    await user.click(await screen.findByRole('option', { name: 'سائل جلي' }));
    await user.keyboard('{Escape}');

    expect(screen.getByText('سائل جلي')).toBeInTheDocument();
  });

  it('inherits the TextField size configured by the application theme', () => {
    const compactTheme = createTheme({
      components: {
        MuiTextField: { defaultProps: { size: 'small' } },
      },
    });

    render(
      <ThemeProvider theme={compactTheme}>
        <SearchSelect
          label="القسم"
          value="category"
          options={[{ value: 'category', label: 'المنظفات' }]}
          onChange={vi.fn()}
        />
      </ThemeProvider>,
    );

    expect(
      screen.getByRole('combobox', { name: 'القسم' }).closest('.MuiInputBase-root'),
    ).toHaveStyle({ height: '40px' });
  });
});
