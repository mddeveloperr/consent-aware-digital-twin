
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms
from torchvision.utils import save_image, make_grid
from PIL import Image
import matplotlib.pyplot as plt
import numpy as np
from tqdm import tqdm
from datetime import datetime
from pathlib import Path
import shutil
import random
import os


# ============================================================================
# CONFIGURATION
# ============================================================================

CONFIG = {
    'epochs': 100,
    'batch_size': 64,
    'latent_dim': 100,
    'ngf': 64,
    'ndf': 64,
    'lr_g': 0.0002,
    'lr_d': 0.0002,
    'beta1': 0.5,
    'sample_interval': 5,
    'checkpoint_interval': 10,
    'image_size': 48
}

# Emotions to train (minority classes)
EMOTIONS_TO_TRAIN = ['anger', 'fear', 'sadness', 'surprise']

# Target counts (match happiness class)
TARGET_TRAIN = 7528
TARGET_TEST = 1827

# Test sets must contain real images only. Synthetic test images measure how well
# the classifier recognises GAN output, not real faces. Keep this False for results.
SYNTHETIC_TEST_IMAGES = False

# Original counts
def _count(split, emotion):
    folder = Path(split) / emotion
    return sum(len(list(folder.glob(ext))) for ext in ('*.png', '*.jpg')) if folder.exists() else 0

# Counted from the dataset itself (train/<emotion>/ and test/<emotion>/)
ORIGINAL_COUNTS = {split: {e: _count(split, e) for e in EMOTIONS_TO_TRAIN} for split in ('train', 'test')}


# ============================================================================
# MODEL ARCHITECTURE
# ============================================================================

class Generator(nn.Module):
    """Generator network: Creates 48x48 grayscale face images from noise"""
    def __init__(self, latent_dim=100, ngf=64):
        super(Generator, self).__init__()
        self.latent_dim = latent_dim
        
        self.main = nn.Sequential(
            # Input: latent_dim x 1 x 1 → Output: ngf*8 x 3 x 3
            nn.ConvTranspose2d(latent_dim, ngf * 8, kernel_size=3, stride=1, padding=0, bias=False),
            nn.BatchNorm2d(ngf * 8),
            nn.ReLU(True),
            
            # ngf*8 x 3 x 3 → ngf*4 x 6 x 6
            nn.ConvTranspose2d(ngf * 8, ngf * 4, kernel_size=4, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(ngf * 4),
            nn.ReLU(True),
            
            # ngf*4 x 6 x 6 → ngf*2 x 12 x 12
            nn.ConvTranspose2d(ngf * 4, ngf * 2, kernel_size=4, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(ngf * 2),
            nn.ReLU(True),
            
            # ngf*2 x 12 x 12 → ngf x 24 x 24
            nn.ConvTranspose2d(ngf * 2, ngf, kernel_size=4, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(ngf),
            nn.ReLU(True),
            
            # ngf x 24 x 24 → 1 x 48 x 48
            nn.ConvTranspose2d(ngf, 1, kernel_size=4, stride=2, padding=1, bias=False),
            nn.Tanh()
        )
        
        self._initialize_weights()
    
    def _initialize_weights(self):
        for m in self.modules():
            if isinstance(m, (nn.Conv2d, nn.ConvTranspose2d)):
                nn.init.normal_(m.weight.data, 0.0, 0.02)
            elif isinstance(m, nn.BatchNorm2d):
                nn.init.normal_(m.weight.data, 1.0, 0.02)
                nn.init.constant_(m.bias.data, 0)
    
    def forward(self, z):
        return self.main(z)


class Discriminator(nn.Module):
    """Discriminator network: Classifies images as real or fake"""
    def __init__(self, ndf=64):
        super(Discriminator, self).__init__()
        
        self.main = nn.Sequential(
            # Input: 1 x 48 x 48 → ndf x 24 x 24
            nn.Conv2d(1, ndf, kernel_size=4, stride=2, padding=1, bias=False),
            nn.LeakyReLU(0.2, inplace=True),
            
            # ndf x 24 x 24 → ndf*2 x 12 x 12
            nn.Conv2d(ndf, ndf * 2, kernel_size=4, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(ndf * 2),
            nn.LeakyReLU(0.2, inplace=True),
            
            # ndf*2 x 12 x 12 → ndf*4 x 6 x 6
            nn.Conv2d(ndf * 2, ndf * 4, kernel_size=4, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(ndf * 4),
            nn.LeakyReLU(0.2, inplace=True),
            
            # ndf*4 x 6 x 6 → ndf*8 x 3 x 3
            nn.Conv2d(ndf * 4, ndf * 8, kernel_size=4, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(ndf * 8),
            nn.LeakyReLU(0.2, inplace=True),
            
            # ndf*8 x 3 x 3 → 1 x 1 x 1
            nn.Conv2d(ndf * 8, 1, kernel_size=3, stride=1, padding=0, bias=False),
            nn.Sigmoid()
        )
        
        self._initialize_weights()
    
    def _initialize_weights(self):
        for m in self.modules():
            if isinstance(m, (nn.Conv2d, nn.ConvTranspose2d)):
                nn.init.normal_(m.weight.data, 0.0, 0.02)
            elif isinstance(m, nn.BatchNorm2d):
                nn.init.normal_(m.weight.data, 1.0, 0.02)
                nn.init.constant_(m.bias.data, 0)
    
    def forward(self, img):
        return self.main(img)


# ============================================================================
# DATASET CLASS
# ============================================================================

class EmotionDataset(Dataset):
    """Custom dataset for loading emotion face images"""
    def __init__(self, image_folder, transform=None):
        self.image_folder = Path(image_folder)
        self.transform = transform
        self.image_paths = []
        
        # Collect all image files
        for ext in ['*.jpg', '*.jpeg', '*.png', '*.bmp']:
            self.image_paths.extend(list(self.image_folder.glob(ext)))
        
        if len(self.image_paths) == 0:
            raise ValueError(f"No images found in {image_folder}")
    
    def __len__(self):
        return len(self.image_paths)
    
    def __getitem__(self, idx):
        img_path = self.image_paths[idx]
        image = Image.open(img_path).convert('L')  # Grayscale
        
        if self.transform:
            image = self.transform(image)
        
        return image


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def count_images_in_folder(folder_path):
    """Count images in a folder"""
    if not os.path.exists(folder_path):
        return 0
    extensions = ['.jpg', '.jpeg', '.png', '.bmp']
    count = 0
    for ext in extensions:
        count += len(list(Path(folder_path).glob(f'*{ext}')))
    return count


def print_dataset_counts(dataset_path='train'):
    """Print dataset counts for all emotions"""
    emotions = ['anger', 'fear', 'happiness', 'neutral', 'sadness', 'surprise']
    
    print("="*70)
    print("DATASET COUNTS")
    print("="*70)
    print(f"{'Emotion':<12} {'Train':<8} {'Test':<8} {'Total':<8}")
    print("-"*40)
    
    for emotion in emotions:
        train_count = count_images_in_folder(f'train/{emotion}')
        test_count = count_images_in_folder(f'test/{emotion}')
        total = train_count + test_count
        print(f"{emotion:<12} {train_count:<8} {test_count:<8} {total:<8}")
    
    print("="*70)


# ============================================================================
# TRAINING FUNCTION
# ============================================================================

def train_gan_for_emotion(emotion, config, device):
    """Train GAN for a specific emotion"""
    print("\n" + "="*70)
    print(f"TRAINING GAN FOR {emotion.upper()}")
    print("="*70)
    
    # Create output directories
    output_dir = Path(f'outputs/{emotion}_gan')
    checkpoint_dir = output_dir / 'checkpoints'
    samples_dir = output_dir / 'samples'
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    samples_dir.mkdir(parents=True, exist_ok=True)
    
    # Data transforms
    transform = transforms.Compose([
        transforms.Resize(config['image_size']),
        transforms.ToTensor(),
        transforms.Normalize([0.5], [0.5])
    ])
    
    # Create dataset and dataloader
    dataset = EmotionDataset(f'train/{emotion}', transform=transform)
    dataloader = DataLoader(
        dataset,
        batch_size=config['batch_size'],
        shuffle=True,
        num_workers=2,
        pin_memory=True
    )
    
    print(f"\n📊 Dataset: {len(dataset)} images")
    print(f"📦 Batches per epoch: {len(dataloader)}")
    
    # Initialize models
    generator = Generator(config['latent_dim'], config['ngf']).to(device)
    discriminator = Discriminator(config['ndf']).to(device)
    
    # Loss and optimizers
    criterion = nn.BCELoss()
    optimizer_G = optim.Adam(generator.parameters(), lr=config['lr_g'], betas=(config['beta1'], 0.999))
    optimizer_D = optim.Adam(discriminator.parameters(), lr=config['lr_d'], betas=(config['beta1'], 0.999))
    
    # Fixed noise for sample generation
    fixed_noise = torch.randn(64, config['latent_dim'], 1, 1).to(device)
    
    # Training history
    history = {'g_loss': [], 'd_loss': [], 'd_real_acc': [], 'd_fake_acc': []}
    
    # Training loop
    print(f"\n🚀 Starting training...\n")
    start_time = datetime.now()
    
    for epoch in range(config['epochs']):
        generator.train()
        discriminator.train()
        
        epoch_g_loss = 0
        epoch_d_loss = 0
        epoch_d_real_acc = 0
        epoch_d_fake_acc = 0
        
        pbar = tqdm(dataloader, desc=f'Epoch {epoch+1}/{config["epochs"]}')
        
        for real_images in pbar:
            batch_size = real_images.size(0)
            real_images = real_images.to(device)
            
            # Labels
            real_label = torch.ones(batch_size, 1, 1, 1).to(device)
            fake_label = torch.zeros(batch_size, 1, 1, 1).to(device)
            
            # Train Discriminator
            optimizer_D.zero_grad()
            real_pred = discriminator(real_images)
            d_loss_real = criterion(real_pred, real_label)
            
            noise = torch.randn(batch_size, config['latent_dim'], 1, 1).to(device)
            fake_images = generator(noise)
            fake_pred = discriminator(fake_images.detach())
            d_loss_fake = criterion(fake_pred, fake_label)
            
            d_loss = d_loss_real + d_loss_fake
            d_loss.backward()
            optimizer_D.step()
            
            # Train Generator
            optimizer_G.zero_grad()
            noise = torch.randn(batch_size, config['latent_dim'], 1, 1).to(device)
            fake_images = generator(noise)
            fake_pred = discriminator(fake_images)
            g_loss = criterion(fake_pred, real_label)
            g_loss.backward()
            optimizer_G.step()
            
            # Accuracies
            d_real_acc = (real_pred > 0.5).float().mean().item()
            d_fake_acc = (fake_pred < 0.5).float().mean().item()
            
            epoch_g_loss += g_loss.item()
            epoch_d_loss += d_loss.item()
            epoch_d_real_acc += d_real_acc
            epoch_d_fake_acc += d_fake_acc
            
            pbar.set_postfix({
                'G': f'{g_loss.item():.3f}',
                'D': f'{d_loss.item():.3f}',
                'D(r)': f'{d_real_acc:.2f}',
                'D(f)': f'{d_fake_acc:.2f}'
            })
        
        # Average metrics
        num_batches = len(dataloader)
        history['g_loss'].append(epoch_g_loss / num_batches)
        history['d_loss'].append(epoch_d_loss / num_batches)
        history['d_real_acc'].append(epoch_d_real_acc / num_batches)
        history['d_fake_acc'].append(epoch_d_fake_acc / num_batches)
        
        # Generate samples
        if (epoch + 1) % config['sample_interval'] == 0:
            generator.eval()
            with torch.no_grad():
                fake_images = generator(fixed_noise)
                fake_images = (fake_images + 1) / 2
                grid = make_grid(fake_images, nrow=8, padding=2)
                save_image(grid, samples_dir / f'epoch_{epoch+1:04d}.png')
            generator.train()
        
        # Save checkpoint
        if (epoch + 1) % config['checkpoint_interval'] == 0:
            checkpoint = {
                'epoch': epoch,
                'generator': generator.state_dict(),
                'discriminator': discriminator.state_dict(),
                'optimizer_G': optimizer_G.state_dict(),
                'optimizer_D': optimizer_D.state_dict(),
                'history': history
            }
            torch.save(checkpoint, checkpoint_dir / f'checkpoint_epoch_{epoch+1}.pth')
            torch.save(checkpoint, checkpoint_dir / 'checkpoint_latest.pth')
    
    # Save final generator
    torch.save(generator.state_dict(), checkpoint_dir / 'generator_best.pth')
    
    elapsed = datetime.now() - start_time
    print(f"\n✓ Training complete for {emotion}! Time: {elapsed}")
    print(f"✓ Checkpoint saved: {checkpoint_dir / 'generator_best.pth'}")
    
    return generator, history


# ============================================================================
# IMAGE GENERATION FUNCTION
# ============================================================================

def generate_images_from_gan(generator, num_images, output_dir, device, latent_dim=100, batch_size=64):
    """Generate synthetic images from trained generator"""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    generator.eval()
    image_count = 0
    
    num_batches = (num_images + batch_size - 1) // batch_size
    
    with torch.no_grad():
        for batch_idx in tqdm(range(num_batches), desc=f"Generating {num_images} images"):
            current_batch_size = min(batch_size, num_images - image_count)
            
            # Generate noise
            noise = torch.randn(current_batch_size, latent_dim, 1, 1).to(device)
            
            # Generate images
            fake_images = generator(noise)
            fake_images = (fake_images + 1) / 2  # Denormalize
            fake_images = fake_images.cpu()
            
            # Save individual images
            for i in range(current_batch_size):
                img_filename = output_path / f"generated_{image_count:06d}.png"
                save_image(fake_images[i], img_filename)
                image_count += 1
    
    print(f"✓ Generated {image_count} images → {output_path}")
    return image_count


# ============================================================================
# DATASET BALANCING FUNCTION
# ============================================================================

def build_balanced_dataset():
    """Build balanced dataset by combining original and synthetic images"""
    print("="*70)
    print("BUILDING BALANCED DATASET")
    print("="*70)
    
    output_dir = Path('balanced_fer2013_dataset')
    output_train = output_dir / 'train'
    output_test = output_dir / 'test'
    
    # Create directories
    all_emotions = ['anger', 'fear', 'happiness', 'neutral', 'sadness', 'surprise']
    for emotion in all_emotions:
        (output_train / emotion).mkdir(parents=True, exist_ok=True)
        (output_test / emotion).mkdir(parents=True, exist_ok=True)
    
    print("\n📁 Processing each emotion...\n")
    
    for emotion in all_emotions:
        print(f"\n{'='*70}")
        print(f"Processing {emotion.upper()}")
        print(f"{'='*70}")
        
        # TRAIN SET
        train_output = output_train / emotion
        source_train = Path(f'train/{emotion}')
        
        # Copy original images
        if source_train.exists():
            originals = list(source_train.glob('*.png')) + list(source_train.glob('*.jpg'))
            
            if emotion == 'neutral':
                # Downsample neutral (too many)
                originals = random.sample(originals, min(TARGET_TRAIN, len(originals)))
            
            print(f"  📥 Copying {len(originals[:TARGET_TRAIN])} original train images...")
            for i, img_path in enumerate(originals[:TARGET_TRAIN]):
                shutil.copy2(img_path, train_output / f"{img_path.stem}_orig{img_path.suffix}")
        
        # Copy synthetic images if needed
        if emotion in EMOTIONS_TO_TRAIN:
            synthetic_dir = Path(f'generated_images/{emotion}/train')
            if synthetic_dir.exists():
                synthetic_images = list(synthetic_dir.glob('*.png'))
                current_count = len(list(train_output.glob('*')))
                needed = TARGET_TRAIN - current_count
                print(f"  🎨 Copying {min(needed, len(synthetic_images))} synthetic train images...")
                for img_path in synthetic_images[:needed]:
                    shutil.copy2(img_path, train_output / img_path.name)
        
        # TEST SET
        test_output = output_test / emotion
        source_test = Path(f'test/{emotion}')
        
        # Copy original images
        if source_test.exists():
            originals = list(source_test.glob('*.png')) + list(source_test.glob('*.jpg'))
            
            if emotion == 'neutral':
                originals = random.sample(originals, min(TARGET_TEST, len(originals)))
            
            print(f"  📥 Copying {len(originals[:TARGET_TEST])} original test images...")
            for i, img_path in enumerate(originals[:TARGET_TEST]):
                shutil.copy2(img_path, test_output / f"{img_path.stem}_orig{img_path.suffix}")
        
        # Copy synthetic images if needed
        if SYNTHETIC_TEST_IMAGES and emotion in EMOTIONS_TO_TRAIN:
            synthetic_dir = Path(f'generated_images/{emotion}/test')
            if synthetic_dir.exists():
                synthetic_images = list(synthetic_dir.glob('*.png'))
                current_count = len(list(test_output.glob('*')))
                needed = TARGET_TEST - current_count
                print(f"  🎨 Copying {min(needed, len(synthetic_images))} synthetic test images...")
                for img_path in synthetic_images[:needed]:
                    shutil.copy2(img_path, test_output / img_path.name)
        
        # Count results
        train_count = count_images_in_folder(train_output)
        test_count = count_images_in_folder(test_output)
        status = "✓" if train_count == TARGET_TRAIN else "⚠"
        print(f"  {status} Final: Train={train_count}, Test={test_count}")
    
    print("\n" + "="*70)
    print("BALANCED DATASET CREATED!")
    print("="*70)


# ============================================================================
# MAIN EXECUTION
# ============================================================================

def main():
    """Main execution function"""
    # Check GPU availability
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"🖥️  Device: {device}")
    if device.type == 'cuda':
        print(f"   GPU: {torch.cuda.get_device_name(0)}")
        print(f"   Memory: {torch.cuda.get_device_properties(0).total_memory / 1e9:.2f} GB")
    
    # Print original dataset counts
    print("\n📊 Original Dataset:")
    print_dataset_counts()
    print(f"\n🎯 Target: {TARGET_TRAIN} train + {TARGET_TEST} test per emotion\n")
    
    # Train GANs for each minority emotion
    print("="*70)
    print("STARTING GAN TRAINING FOR ALL EMOTIONS")
    print("="*70)
    print(f"\n🎯 Training {len(EMOTIONS_TO_TRAIN)} GANs: {EMOTIONS_TO_TRAIN}")
    print(f"⏰ Estimated time: 12-15 hours")
    print(f"🖥️  Device: {device}\n")
    
    overall_start = datetime.now()
    trained_generators = {}
    
    for emotion in EMOTIONS_TO_TRAIN:
        try:
            generator, history = train_gan_for_emotion(emotion, CONFIG, device)
            trained_generators[emotion] = generator
            
            # Plot training curves
            fig, axes = plt.subplots(1, 2, figsize=(14, 5))
            axes[0].plot(history['g_loss'], label='Generator Loss', alpha=0.7)
            axes[0].plot(history['d_loss'], label='Discriminator Loss', alpha=0.7)
            axes[0].set_xlabel('Epoch')
            axes[0].set_ylabel('Loss')
            axes[0].set_title(f'{emotion.capitalize()} GAN - Training Losses')
            axes[0].legend()
            axes[0].grid(True, alpha=0.3)
            
            axes[1].plot(history['d_real_acc'], label='D(real) Accuracy', alpha=0.7)
            axes[1].plot(history['d_fake_acc'], label='D(fake) Accuracy', alpha=0.7)
            axes[1].set_xlabel('Epoch')
            axes[1].set_ylabel('Accuracy')
            axes[1].set_title('Discriminator Accuracy')
            axes[1].legend()
            axes[1].grid(True, alpha=0.3)
            
            plt.tight_layout()
            plt.savefig(f'outputs/{emotion}_gan/training_curves.png', dpi=150)
            plt.close()
            
        except Exception as e:
            print(f"\n❌ Error training {emotion}: {e}")
            continue
    
    overall_elapsed = datetime.now() - overall_start
    
    print("\n" + "="*70)
    print("ALL GAN TRAINING COMPLETE!")
    print("="*70)
    print(f"✓ Total time: {overall_elapsed}")
    print(f"✓ Trained GANs: {list(trained_generators.keys())}")
    
    # Generate synthetic images
    print("\n" + "="*70)
    print("GENERATING SYNTHETIC IMAGES")
    print("="*70)
    
    generation_plan = {}
    for emotion in EMOTIONS_TO_TRAIN:
        train_needed = max(0, TARGET_TRAIN - ORIGINAL_COUNTS['train'][emotion])
        test_needed = max(0, TARGET_TEST - ORIGINAL_COUNTS['test'][emotion]) if SYNTHETIC_TEST_IMAGES else 0
        generation_plan[emotion] = {'train': train_needed, 'test': test_needed}
        print(f"{emotion:<12} Train: {train_needed:<6} Test: {test_needed:<6}")
    
    for emotion in EMOTIONS_TO_TRAIN:
        if emotion not in trained_generators:
            print(f"⚠ Skipping {emotion} - GAN not trained")
            continue
        
        generator = trained_generators[emotion]
        plan = generation_plan[emotion]
        
        # Generate train images
        if plan['train'] > 0:
            print(f"\n📊 {emotion} - Train: {plan['train']} images")
            generate_images_from_gan(
                generator, plan['train'],
                f'generated_images/{emotion}/train',
                device, CONFIG['latent_dim'], CONFIG['batch_size']
            )
        
        # Generate test images
        if plan['test'] > 0:
            print(f"📊 {emotion} - Test: {plan['test']} images")
            generate_images_from_gan(
                generator, plan['test'],
                f'generated_images/{emotion}/test',
                device, CONFIG['latent_dim'], CONFIG['batch_size']
            )
    
    print("\n✓ All synthetic images generated!")
    
    # Build balanced dataset
    build_balanced_dataset()
    
    # Final verification
    print("\n" + "="*70)
    print("FINAL VERIFICATION")
    print("="*70)
    all_emotions = ['anger', 'fear', 'happiness', 'neutral', 'sadness', 'surprise']
    print(f"\n{'Emotion':<12} {'Train':<8} {'Test':<8} {'Status':<10}")
    print("-"*50)
    
    all_perfect = True
    for emotion in all_emotions:
        train_count = count_images_in_folder(f'balanced_fer2013_dataset/train/{emotion}')
        test_count = count_images_in_folder(f'balanced_fer2013_dataset/test/{emotion}')
        is_perfect = (train_count == TARGET_TRAIN)
        status = "✓ Perfect" if is_perfect else "⚠ Check"
        if not is_perfect:
            all_perfect = False
        print(f"{emotion:<12} {train_count:<8} {test_count:<8} {status:<10}")
    
    if all_perfect:
        print("\n🎉 SUCCESS! All emotions perfectly balanced!")
    else:
        print("\n⚠ Some emotions don't match target counts")
    
    print("\n✅ COMPLETE! Balanced dataset created in 'balanced_fer2013_dataset/'")


if __name__ == "__main__":
    main()
