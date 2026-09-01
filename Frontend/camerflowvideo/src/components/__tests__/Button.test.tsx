import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import Button from '../Button';

describe('Button Component', () => {
  const defaultProps = {
    children: 'Test Button',
    onClick: jest.fn(),
  };

  beforeEach(() => {
    jest.clearAllMocks();
  });

  describe('Rendu de Base', () => {
    test('devrait rendre le bouton avec le texte par défaut', () => {
      render(<Button {...defaultProps} />);
      
      const button = screen.getByRole('button', { name: 'Test Button' });
      expect(button).toBeInTheDocument();
      expect(button).toHaveTextContent('Test Button');
    });

    test('devrait rendre avec les classes CSS de base', () => {
      render(<Button {...defaultProps} />);
      
      const button = screen.getByRole('button');
      expect(button).toHaveClass('w-full');
      expect(button).toHaveClass('py-3.5');
      expect(button).toHaveClass('px-4');
      expect(button).toHaveClass('rounded-xl');
      expect(button).toHaveClass('text-base');
      expect(button).toHaveClass('font-semibold');
      expect(button).toHaveClass('transition-all');
      expect(button).toHaveClass('duration-300');
      expect(button).toHaveClass('mt-6');
      expect(button).toHaveClass('relative');
      expect(button).toHaveClass('overflow-hidden');
    });

    test('devrait accepter des classes CSS additionnelles', () => {
      render(<Button {...defaultProps} className="custom-class another-class" />);
      
      const button = screen.getByRole('button');
      expect(button).toHaveClass('custom-class');
      expect(button).toHaveClass('another-class');
    });
  });

  describe('Variants', () => {
    test('devrait appliquer les classes primary par défaut', () => {
      render(<Button {...defaultProps} />);
      
      const button = screen.getByRole('button');
      expect(button).toHaveClass('bg-gradient-to-br');
      expect(button).toHaveClass('from-primary');
      expect(button).toHaveClass('to-primary-hover');
      expect(button).toHaveClass('text-white');
      expect(button).toHaveClass('shadow-[0_4px_12px_rgba(26,115,232,0.3)]');
    });

    test('devrait appliquer les classes secondary', () => {
      render(<Button {...defaultProps} variant="secondary" />);
      
      const button = screen.getByRole('button');
      expect(button).toHaveClass('bg-gray-200');
      expect(button).toHaveClass('text-slate-700');
      expect(button).toHaveClass('shadow-md');
    });

    test('devrait appliquer les classes outline', () => {
      render(<Button {...defaultProps} variant="outline" />);
      
      const button = screen.getByRole('button');
      expect(button).toHaveClass('border');
      expect(button).toHaveClass('border-gray-300');
      expect(button).toHaveClass('bg-white');
      expect(button).toHaveClass('text-gray-700');
    });
  });

  describe('État Loading', () => {
    test('devrait afficher "Chargement..." quand loading est true', () => {
      render(<Button {...defaultProps} loading />);
      
      const button = screen.getByRole('button');
      expect(button).toHaveTextContent('Chargement...');
      expect(button).not.toHaveTextContent('Test Button');
    });

    test('devrait désactiver le bouton quand loading est true', () => {
      render(<Button {...defaultProps} loading />);
      
      const button = screen.getByRole('button');
      expect(button).toBeDisabled();
    });

    test('devrait combiner loading avec disabled', () => {
      render(<Button {...defaultProps} loading disabled />);
      
      const button = screen.getByRole('button');
      expect(button).toBeDisabled();
      expect(button).toHaveTextContent('Chargement...');
    });

    test('devrait afficher le contenu normal quand loading est false', () => {
      render(<Button {...defaultProps} loading={false} />);
      
      const button = screen.getByRole('button');
      expect(button).toHaveTextContent('Test Button');
      expect(button).not.toBeDisabled();
    });
  });

  describe('État Disabled', () => {
    test('devrait désactiver le bouton quand disabled est true', () => {
      render(<Button {...defaultProps} disabled />);
      
      const button = screen.getByRole('button');
      expect(button).toBeDisabled();
    });

    test('devrait appliquer les classes disabled', () => {
      render(<Button {...defaultProps} disabled />);
      
      const button = screen.getByRole('button');
      expect(button).toHaveClass('disabled:opacity-60');
      expect(button).toHaveClass('disabled:cursor-not-allowed');
      expect(button).toHaveClass('disabled:transform-none');
    });

    test('devrait rester activé quand disabled est false', () => {
      render(<Button {...defaultProps} disabled={false} />);
      
      const button = screen.getByRole('button');
      expect(button).not.toBeDisabled();
    });
  });

  describe('Événements et Interactions', () => {
    test('devrait appeler onClick quand on clique', async () => {
      const user = userEvent.setup();
      render(<Button {...defaultProps} />);
      
      const button = screen.getByRole('button');
      await user.click(button);
      
      expect(defaultProps.onClick).toHaveBeenCalledTimes(1);
    });

    test('devrait ne pas appeler onClick quand le bouton est disabled', async () => {
      const user = userEvent.setup();
      render(<Button {...defaultProps} disabled />);
      
      const button = screen.getByRole('button');
      await user.click(button);
      
      expect(defaultProps.onClick).not.toHaveBeenCalled();
    });

    test('devrait ne pas appeler onClick quand le bouton est en loading', async () => {
      const user = userEvent.setup();
      render(<Button {...defaultProps} loading />);
      
      const button = screen.getByRole('button');
      await user.click(button);
      
      expect(defaultProps.onClick).not.toHaveBeenCalled();
    });

    test('devrait propager les autres props HTML', () => {
      render(
        <Button
          {...defaultProps}
          type="submit"
          aria-label="Submit form"
          data-testid="submit-button"
        />
      );
      
      const button = screen.getByTestId('submit-button');
      expect(button).toHaveAttribute('type', 'submit');
      expect(button).toHaveAttribute('aria-label', 'Submit form');
    });
  });

  describe('Accessibilité', () => {
    test('devrait avoir le rôle button', () => {
      render(<Button {...defaultProps} />);
      
      const button = screen.getByRole('button');
      expect(button).toBeInTheDocument();
    });

    test('devrait supporter aria-label', () => {
      render(<Button {...defaultProps} aria-label="Action button" />);
      
      const button = screen.getByRole('button', { name: 'Action button' });
      expect(button).toBeInTheDocument();
    });

    test('devrait supporter aria-describedby', () => {
      render(
        <div>
          <Button {...defaultProps} aria-describedby="description" />
          <span id="description">Description du bouton</span>
        </div>
      );
      
      const button = screen.getByRole('button');
      expect(button).toHaveAttribute('aria-describedby', 'description');
    });
  });

  describe('Contenu Complexes', () => {
    test('devrait supporter les enfants complexes (icônes + texte)', () => {
      render(
        <Button {...defaultProps}>
          <span data-testid="icon">🚀</span>
          <span>With Icon</span>
        </Button>
      );
      
      const button = screen.getByRole('button');
      const icon = screen.getByTestId('icon');
      
      expect(button).toBeInTheDocument();
      expect(icon).toBeInTheDocument();
      expect(button).toHaveTextContent('🚀With Icon');
    });

    test('devrait supporter les enfants de type ReactNode', () => {
      render(
        <Button {...defaultProps}>
          <div data-testid="complex-child">
            <h3>Complex Content</h3>
            <p>Description</p>
          </div>
        </Button>
      );
      
      const button = screen.getByRole('button');
      const complexChild = screen.getByTestId('complex-child');
      
      expect(button).toContainElement(complexChild);
      expect(complexChild).toHaveTextContent('Complex Content');
      expect(complexChild).toHaveTextContent('Description');
    });
  });

  describe('Cas Limites', () => {
    test('devrait gérer les enfants vides', () => {
      render(<Button {...defaultProps} children="" />);
      
      const button = screen.getByRole('button');
      expect(button).toHaveTextContent('');
    });

    test('devrait gérer les enfants null/undefined', () => {
      render(<Button {...defaultProps} children={null} />);
      
      const button = screen.getByRole('button');
      expect(button).toBeInTheDocument();
      expect(button).toHaveTextContent('');
    });

    test('devrait gérer les enfants numériques', () => {
      render(<Button {...defaultProps} children={123} />);
      
      const button = screen.getByRole('button');
      expect(button).toHaveTextContent('123');
    });

    test('devrait combiner toutes les props', () => {
      render(
        <Button
          variant="outline"
          loading
          disabled
          className="test-class"
          data-testid="complex-button"
        >
          Complex Button
        </Button>
      );
      
      const button = screen.getByTestId('complex-button');
      expect(button).toHaveTextContent('Chargement...');
      expect(button).toBeDisabled();
      expect(button).toHaveClass('border');
      expect(button).toHaveClass('test-class');
    });
  });

  describe('Intégration avec Formulaires', () => {
    test('devrait fonctionner dans un formulaire', () => {
      const handleSubmit = jest.fn();
      
      render(
        <form onSubmit={handleSubmit}>
          <Button {...defaultProps} type="submit">
            Submit
          </Button>
        </form>
      );
      
      const button = screen.getByRole('button');
      expect(button).toHaveAttribute('type', 'submit');
    });

    test('devrait respecter l\'attribut form', () => {
      render(
        <div>
          <form id="test-form"></form>
          <Button {...defaultProps} form="test-form">
            Submit
          </Button>
        </div>
      );
      
      const button = screen.getByRole('button');
      expect(button).toHaveAttribute('form', 'test-form');
    });
  });
});
